from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import os
from bson.objectid import ObjectId
from mongo_client import db  # import your MongoDB client

app = Flask(__name__)
app.secret_key = os.environ.get('SESSION_SECRET', 'vedaai-secret-key-2024')
csrf = CSRFProtect(app)


# --------------------------
# Decorators
# --------------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to continue', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to continue', 'warning')
            return redirect(url_for('login'))

        user = db.users.find_one({"_id": ObjectId(session['user_id'])})
        if not user or not user.get('is_admin', False):
            flash('Admin access required', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function


# --------------------------
# Routes
# --------------------------
@app.route('/')
def index():
    categories = list(db.categories.find().sort('name', 1))
    category_id = request.args.get('category')
    search_query = request.args.get('search', '').strip()

    products = []
    if search_query:
        products = list(db.products.find({"name": {"$regex": search_query, "$options": "i"}}))
    elif category_id:
        products = list(db.products.find({"category_id": category_id}))
    else:
        products = list(db.products.find().sort("created_at", -1).limit(50))

    # Add category names
    for product in products:
        category = db.categories.find_one({"_id": ObjectId(product["category_id"])})
        product["category_name"] = category["name"] if category else ""

    cart_count = 0
    if 'user_id' in session:
        cart_items = list(db.cart.find({"user_id": session['user_id']}))
        cart_count = sum(item['quantity'] for item in cart_items)

    return render_template('index.html', products=products, categories=categories, cart_count=cart_count, search_query=search_query)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        if not username or not email or not password:
            flash('All fields are required', 'danger')
            return redirect(url_for('register'))

        if db.users.find_one({"email": email}):
            flash('Email already exists', 'danger')
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)
        db.users.insert_one({
            "username": username,
            "email": email,
            "password": hashed_password,
            "is_admin": False
        })
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = db.users.find_one({"email": email})
        if user and check_password_hash(user['password'], password):
            session['user_id'] = str(user["_id"])
            session['username'] = user['username']
            session['is_admin'] = user.get('is_admin', False)
            flash(f'Welcome back, {user["username"]}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid email or password', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))


@app.route('/cart')
@login_required
def cart():
    cart_items = []
    for item in db.cart.find({"user_id": session['user_id']}):
        product = db.products.find_one({"_id": ObjectId(item['product_id'])})
        cart_items.append({
            "id": str(item["_id"]),
            "quantity": item["quantity"],
            "product_id": str(product["_id"]),
            "name": product["name"],
            "price": float(product["price"]),
            "unit": product.get("unit"),
            "image_url": product.get("image_url"),
            "subtotal": item["quantity"] * float(product["price"])
        })
    total = sum(item['subtotal'] for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)


@app.route('/add-to-cart/<product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    existing = db.cart.find_one({"user_id": session['user_id'], "product_id": product_id})
    if existing:
        db.cart.update_one({"_id": existing["_id"]}, {"$inc": {"quantity": 1}})
    else:
        db.cart.insert_one({"user_id": session['user_id'], "product_id": product_id, "quantity": 1})

    cart_items = list(db.cart.find({"user_id": session['user_id']}))
    cart_count = sum(item['quantity'] for item in cart_items)
    return jsonify({"success": True, "cart_count": cart_count})


@app.route('/update-cart/<cart_id>', methods=['POST'])
@login_required
def update_cart(cart_id):
    data = request.get_json()
    quantity = data.get('quantity', 1)
    if quantity < 1:
        return jsonify({"success": False, "error": "Invalid quantity"}), 400
    db.cart.update_one({"_id": ObjectId(cart_id), "user_id": session['user_id']}, {"$set": {"quantity": quantity}})
    return jsonify({"success": True})


@app.route('/remove-from-cart/<cart_id>', methods=['POST'])
@login_required
def remove_from_cart(cart_id):
    db.cart.delete_one({"_id": ObjectId(cart_id), "user_id": session['user_id']})
    return jsonify({"success": True})


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if request.method == 'POST':
        address = request.form.get('address')
        payment_method = request.form.get('payment_method')
        cart_items = list(db.cart.find({"user_id": session['user_id']}))
        if not cart_items:
            flash('Your cart is empty', 'warning')
            return redirect(url_for('cart'))

        total = 0
        for item in cart_items:
            product = db.products.find_one({"_id": ObjectId(item["product_id"])})
            total += item["quantity"] * float(product["price"])

        order_id = db.orders.insert_one({
            "user_id": session['user_id'],
            "total_amount": total,
            "delivery_address": address,
            "payment_method": payment_method,
            "status": "confirmed",
            "created_at": datetime.utcnow()
        }).inserted_id

        for item in cart_items:
            product = db.products.find_one({"_id": ObjectId(item["product_id"])})
            db.order_items.insert_one({
                "order_id": order_id,
                "product_id": product["_id"],
                "quantity": item["quantity"],
                "price": float(product["price"])
            })

        db.cart.delete_many({"user_id": session['user_id']})
        flash('Order placed successfully!', 'success')
        return redirect(url_for('order_details', order_id=str(order_id)))

    cart_items = []
    total = 0
    for item in db.cart.find({"user_id": session['user_id']}):
        product = db.products.find_one({"_id": ObjectId(item["product_id"])})
        subtotal = item["quantity"] * float(product["price"])
        total += subtotal
        cart_items.append({
            "quantity": item["quantity"],
            "name": product["name"],
            "price": float(product["price"]),
            "unit": product.get("unit"),
            "subtotal": subtotal
        })
    return render_template('checkout.html', cart_items=cart_items, total=total)


@app.route('/orders')
@login_required
def orders():
    user_orders = list(db.orders.find({"user_id": session['user_id']}).sort("created_at", -1))
    return render_template('orders.html', orders=user_orders)


@app.route('/order/<order_id>')
@login_required
def order_details(order_id):
    order = db.orders.find_one({"_id": ObjectId(order_id), "user_id": session['user_id']})
    if not order:
        flash('Order not found', 'danger')
        return redirect(url_for('orders'))

    items = []
    for item in db.order_items.find({"order_id": ObjectId(order_id)}):
        product = db.products.find_one({"_id": ObjectId(item["product_id"])})
        items.append({
            "quantity": item["quantity"],
            "price": float(item["price"]),
            "name": product["name"],
            "unit": product.get("unit")
        })
    return render_template('order_details.html', order=order, items=items)


# --------------------------
# Admin Routes
# --------------------------
@app.route('/admin')
@admin_required
def admin_dashboard():
    product_count = db.products.count_documents({})
    order_count = db.orders.count_documents({})
    user_count = db.users.count_documents({})

    total_revenue = sum(o["total_amount"] for o in db.orders.find({"status": {"$ne": "cancelled"}}))
    recent_orders = list(db.orders.find().sort("created_at", -1).limit(10))
    return render_template('admin/dashboard.html', product_count=product_count,
                           order_count=order_count, user_count=user_count,
                           total_revenue=total_revenue, recent_orders=recent_orders)


@app.route('/admin/products')
@admin_required
def admin_products():
    products = list(db.products.find().sort("created_at", -1))
    for product in products:
        category = db.categories.find_one({"_id": ObjectId(product["category_id"])})
        product["category_name"] = category["name"] if category else ""
    categories = list(db.categories.find().sort("name", 1))
    return render_template('admin/products.html', products=products, categories=categories)


@app.route('/admin/products/add', methods=['POST'])
@admin_required
def admin_add_product():
    name = request.form.get('name')
    description = request.form.get('description')
    price = request.form.get('price')
    category_id = request.form.get('category_id')
    unit = request.form.get('unit')
    image_url = request.form.get('image_url')
    stock = int(request.form.get('stock', 100))

    db.products.insert_one({
        "name": name,
        "description": description,
        "price": float(price),
        "category_id": category_id,
        "unit": unit,
        "image_url": image_url,
        "stock": stock,
        "created_at": datetime.utcnow()
    })
    flash('Product added successfully', 'success')
    return redirect(url_for('admin_products'))


@app.route('/admin/products/delete/<product_id>', methods=['POST'])
@admin_required
def admin_delete_product(product_id):
    db.products.delete_one({"_id": ObjectId(product_id)})
    flash('Product deleted successfully', 'success')
    return redirect(url_for('admin_products'))


@app.route('/admin/orders')
@admin_required
def admin_orders():
    orders_list = []
    for order in db.orders.find().sort("created_at", -1):
        user = db.users.find_one({"_id": ObjectId(order["user_id"])})
        order_data = {**order, "username": user["username"], "email": user["email"]}
        orders_list.append(order_data)
    return render_template('admin/orders.html', orders=orders_list)


@app.route('/admin/orders/update-status/<order_id>', methods=['POST'])
@admin_required
def admin_update_order_status(order_id):
    status = request.form.get('status')
    db.orders.update_one({"_id": ObjectId(order_id)}, {"$set": {"status": status}})
    flash('Order status updated', 'success')
    return redirect(url_for('admin_orders'))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
