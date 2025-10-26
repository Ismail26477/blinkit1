import json
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from config import Config
from models import db, User, Product, Order
from forms import LoginForm, RegisterForm, ProductForm
from werkzeug.security import generate_password_hash, check_password_hash
from difflib import get_close_matches
from collections import Counter
from math import sqrt

def tag_similarity(tags_a, tags_b):
    a = set(t.strip().lower() for t in tags_a.split(',') if t.strip())
    b = set(t.strip().lower() for t in tags_b.split(',') if t.strip())
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / sqrt(len(a) * len(b))

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

with app.app_context():
    db.create_all()
    if Product.query.count() == 0:
        try:
            with open('sample_data.json') as f:
                products = json.load(f)
                for p in products:
                    prod = Product(name=p['name'], description=p.get('description',''), price=p['price'], stock=p.get('stock',0), image=p.get('image',''), tags=p.get('tags',''))
                    db.session.add(prod)
                db.session.commit()
        except Exception as e:
            print('No sample data loaded:', e)

def login_user(user):
    session['user_id'] = user.id
    session['is_admin'] = bool(user.is_admin)

def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return User.query.get(uid)

@app.route('/')
def index():
    q = request.args.get('q','').strip()
    products = Product.query.filter(Product.stock > 0).all()
    if q:
        q_lower = q.lower()
        by_name = [p for p in products if q_lower in p.name.lower() or q_lower in (p.description or '').lower()]
        if not by_name:
            names = [p.name for p in products]
            matches = get_close_matches(q, names, n=8, cutoff=0.5)
            by_name = [p for p in products if p.name in matches]
        tag_matches = [p for p in products if q_lower in (p.tags or '').lower()]
        seen = set()
        res = []
        for p in (by_name + tag_matches):
            if p.id not in seen:
                res.append(p)
                seen.add(p.id)
        products = res
    return render_template('index.html', products=products, query=q)

@app.route('/product/<int:product_id>')
def product_page(product_id):
    p = Product.query.get_or_404(product_id)
    others = Product.query.filter(Product.id != p.id).all()
    scored = [(o, tag_similarity(p.tags or '', o.tags or '')) for o in others]
    scored.sort(key=lambda x: x[1], reverse=True)
    recommendations = [s[0] for s in scored[:4]]
    return render_template('product.html', product=p, recommendations=recommendations)

@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    items = []
    total = 0.0
    for pid_str, qty in cart.items():
        prod = Product.query.get(int(pid_str))
        if prod:
            items.append({'product':prod, 'qty':qty, 'line_total': round(prod.price * qty,2)})
            total += prod.price * qty
    return render_template('cart.html', items=items, total=round(total,2))

@app.route('/cart/add/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    qty = int(request.form.get('qty',1))
    cart = session.get('cart', {})
    cart[str(product_id)] = cart.get(str(product_id), 0) + qty
    session['cart'] = cart
    flash('Added to cart')
    return redirect(request.referrer or url_for('index'))

@app.route('/cart/update', methods=['POST'])
def update_cart():
    cart = session.get('cart', {})
    for pid, qty in request.form.items():
        if pid.startswith('qty_'):
            pid_num = pid.split('_',1)[1]
            try:
                q = int(qty)
            except:
                q = 0
            if q <= 0:
                cart.pop(pid_num, None)
            else:
                cart[pid_num] = q
    session['cart'] = cart
    return redirect(url_for('view_cart'))

@app.route('/checkout', methods=['GET','POST'])
def checkout():
    if request.method == 'POST':
        cart = session.get('cart', {})
        if not cart:
            flash('Cart empty')
            return redirect(url_for('index'))
        items = []
        total = 0.0
        for pid_str, qty in cart.items():
            prod = Product.query.get(int(pid_str))
            if prod:
                items.append({'id':prod.id,'name':prod.name,'qty':qty,'price':prod.price})
                total += prod.price * qty
                prod.stock = max(0, prod.stock - qty)
        order = Order(user_id=session.get('user_id'), items_json=json.dumps(items), total=total, status='placed')
        db.session.add(order)
        db.session.commit()
        session['cart'] = {}
        flash('Order placed successfully! Order ID: {}'.format(order.id))
        return redirect(url_for('orders'))
    return render_template('checkout.html')

@app.route('/orders')
def orders():
    uid = session.get('user_id')
    if uid:
        user_orders = Order.query.filter_by(user_id=uid).order_by(Order.created_at.desc()).all()
    else:
        user_orders = []
    return render_template('orders.html', orders=user_orders)

@app.route('/login', methods=['GET','POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash('Logged in')
            return redirect(url_for('index'))
        flash('Invalid credentials')
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET','POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash('Email already registered')
            return redirect(url_for('login'))
        u = User(email=form.email.data.lower(), password=generate_password_hash(form.password.data))
        db.session.add(u)
        db.session.commit()
        login_user(u)
        flash('Welcome!')
        return redirect(url_for('index'))
    return render_template('register.html', form=form)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/admin', methods=['GET','POST'])
def admin_panel():
    if not session.get('is_admin'):
        flash('Admin access required')
        return redirect(url_for('login'))
    form = ProductForm()
    if form.validate_on_submit():
        p = Product(name=form.name.data, description=form.description.data, price=form.price.data, stock=form.stock.data, tags=form.tags.data)
        db.session.add(p)
        db.session.commit()
        flash('Product added')
        return redirect(url_for('admin_panel'))
    products = Product.query.order_by(Product.id.desc()).all()
    orders = Order.query.order_by(Order.created_at.desc()).limit(20).all()
    return render_template('admin.html', form=form, products=products, orders=orders)

@app.route('/api/search')
def api_search():
    q = request.args.get('q','').strip().lower()
    products = Product.query.filter(Product.stock > 0).all()
    if not q:
        res = [{'id':p.id,'name':p.name,'price':p.price,'image':p.image} for p in products[:20]]
        return jsonify(res)
    results = [p for p in products if q in p.name.lower() or q in (p.description or '').lower() or q in (p.tags or '').lower()]
    if not results:
        names = [p.name for p in products]
        matches = get_close_matches(q, names, n=8, cutoff=0.5)
        results = [p for p in products if p.name in matches]
    res = [{'id':p.id,'name':p.name,'price':p.price,'image':p.image} for p in results]
    return jsonify(res)

if __name__ == '__main__':
    app.run(debug=True)
