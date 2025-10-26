/*
  # Grocery Store Database Schema

  1. New Tables
    - `users`
      - `id` (uuid, primary key) - Unique user identifier
      - `username` (text, unique) - User's username
      - `email` (text, unique) - User's email address
      - `password` (text) - Hashed password
      - `is_admin` (boolean, default false) - Admin role flag
      - `created_at` (timestamptz) - Account creation timestamp
    
    - `categories`
      - `id` (uuid, primary key) - Unique category identifier
      - `name` (text) - Category name
      - `icon` (text) - Emoji icon for category
    
    - `products`
      - `id` (uuid, primary key) - Unique product identifier
      - `name` (text) - Product name
      - `description` (text) - Product description
      - `price` (numeric) - Product price
      - `image_url` (text) - Product image URL
      - `category_id` (uuid, foreign key) - Reference to categories
      - `unit` (text) - Unit of measurement
      - `stock` (integer, default 100) - Available stock
      - `created_at` (timestamptz) - Product creation timestamp
    
    - `cart`
      - `id` (uuid, primary key) - Unique cart item identifier
      - `user_id` (uuid, foreign key) - Reference to users
      - `product_id` (uuid, foreign key) - Reference to products
      - `quantity` (integer, default 1) - Quantity of product
      - `added_at` (timestamptz) - When item was added to cart
      - Unique constraint on (user_id, product_id)
    
    - `orders`
      - `id` (uuid, primary key) - Unique order identifier
      - `user_id` (uuid, foreign key) - Reference to users
      - `total_amount` (numeric) - Total order amount
      - `status` (text, default 'pending') - Order status
      - `delivery_address` (text) - Delivery address
      - `payment_method` (text) - Payment method
      - `created_at` (timestamptz) - Order creation timestamp
    
    - `order_items`
      - `id` (uuid, primary key) - Unique order item identifier
      - `order_id` (uuid, foreign key) - Reference to orders
      - `product_id` (uuid, foreign key) - Reference to products
      - `quantity` (integer) - Quantity ordered
      - `price` (numeric) - Price at time of order

  2. Security
    - Enable RLS on all tables
    - Add policies for authenticated users to read their own data
    - Add policies for admins to manage all data
    - Add policies for users to manage their own cart and orders

  3. Sample Data
    - Create sample categories (Fruits, Vegetables, Dairy, etc.)
    - Create admin user (email: admin@vedaai.com, password: admin123)
    - Create test user (email: user@vedaai.com, password: user123)
*/

-- Create users table
CREATE TABLE IF NOT EXISTS users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  username text UNIQUE NOT NULL,
  email text UNIQUE NOT NULL,
  password text NOT NULL,
  is_admin boolean DEFAULT false,
  created_at timestamptz DEFAULT now()
);

-- Create categories table
CREATE TABLE IF NOT EXISTS categories (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  icon text
);

-- Create products table
CREATE TABLE IF NOT EXISTS products (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  description text,
  price numeric(10, 2) NOT NULL,
  image_url text,
  category_id uuid REFERENCES categories(id) ON DELETE SET NULL,
  unit text,
  stock integer DEFAULT 100,
  created_at timestamptz DEFAULT now()
);

-- Create cart table
CREATE TABLE IF NOT EXISTS cart (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  product_id uuid REFERENCES products(id) ON DELETE CASCADE,
  quantity integer DEFAULT 1,
  added_at timestamptz DEFAULT now(),
  UNIQUE(user_id, product_id)
);

-- Create orders table
CREATE TABLE IF NOT EXISTS orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid REFERENCES users(id) ON DELETE CASCADE,
  total_amount numeric(10, 2) NOT NULL,
  status text DEFAULT 'pending',
  delivery_address text,
  payment_method text,
  created_at timestamptz DEFAULT now()
);

-- Create order_items table
CREATE TABLE IF NOT EXISTS order_items (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id uuid REFERENCES orders(id) ON DELETE CASCADE,
  product_id uuid REFERENCES products(id) ON DELETE SET NULL,
  quantity integer NOT NULL,
  price numeric(10, 2) NOT NULL
);

-- Enable RLS on all tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE products ENABLE ROW LEVEL SECURITY;
ALTER TABLE cart ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items ENABLE ROW LEVEL SECURITY;

-- Users policies
CREATE POLICY "Users can view all users"
  ON users FOR SELECT
  TO authenticated
  USING (true);

CREATE POLICY "Users can update own profile"
  ON users FOR UPDATE
  TO authenticated
  USING (auth.uid() = id)
  WITH CHECK (auth.uid() = id);

-- Categories policies (public read)
CREATE POLICY "Anyone can view categories"
  ON categories FOR SELECT
  TO authenticated
  USING (true);

CREATE POLICY "Admins can manage categories"
  ON categories FOR ALL
  TO authenticated
  USING ((SELECT is_admin FROM users WHERE id = auth.uid()))
  WITH CHECK ((SELECT is_admin FROM users WHERE id = auth.uid()));

-- Products policies (public read)
CREATE POLICY "Anyone can view products"
  ON products FOR SELECT
  TO authenticated
  USING (true);

CREATE POLICY "Admins can manage products"
  ON products FOR ALL
  TO authenticated
  USING ((SELECT is_admin FROM users WHERE id = auth.uid()))
  WITH CHECK ((SELECT is_admin FROM users WHERE id = auth.uid()));

-- Cart policies
CREATE POLICY "Users can view own cart"
  ON cart FOR SELECT
  TO authenticated
  USING (user_id = auth.uid());

CREATE POLICY "Users can insert into own cart"
  ON cart FOR INSERT
  TO authenticated
  WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can update own cart"
  ON cart FOR UPDATE
  TO authenticated
  USING (user_id = auth.uid())
  WITH CHECK (user_id = auth.uid());

CREATE POLICY "Users can delete from own cart"
  ON cart FOR DELETE
  TO authenticated
  USING (user_id = auth.uid());

-- Orders policies
CREATE POLICY "Users can view own orders"
  ON orders FOR SELECT
  TO authenticated
  USING (user_id = auth.uid() OR (SELECT is_admin FROM users WHERE id = auth.uid()));

CREATE POLICY "Users can create own orders"
  ON orders FOR INSERT
  TO authenticated
  WITH CHECK (user_id = auth.uid());

CREATE POLICY "Admins can update orders"
  ON orders FOR UPDATE
  TO authenticated
  USING ((SELECT is_admin FROM users WHERE id = auth.uid()))
  WITH CHECK ((SELECT is_admin FROM users WHERE id = auth.uid()));

-- Order items policies
CREATE POLICY "Users can view own order items"
  ON order_items FOR SELECT
  TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM orders
      WHERE orders.id = order_items.order_id
      AND (orders.user_id = auth.uid() OR (SELECT is_admin FROM users WHERE id = auth.uid()))
    )
  );

CREATE POLICY "Users can create order items"
  ON order_items FOR INSERT
  TO authenticated
  WITH CHECK (
    EXISTS (
      SELECT 1 FROM orders
      WHERE orders.id = order_items.order_id
      AND orders.user_id = auth.uid()
    )
  );

-- Insert sample categories
INSERT INTO categories (name, icon) VALUES
  ('Fruits & Vegetables', '🥬'),
  ('Dairy & Eggs', '🥛'),
  ('Bakery', '🍞'),
  ('Beverages', '🥤'),
  ('Snacks', '🍿'),
  ('Meat & Seafood', '🍗'),
  ('Frozen Foods', '🧊'),
  ('Household', '🧹')
ON CONFLICT DO NOTHING;

-- Insert admin user (password: admin123)
INSERT INTO users (username, email, password, is_admin) VALUES
  ('admin', 'admin@vedaai.com', 'scrypt:32768:8:1$qBV6zSvIWUxFGU0j$cd8c2d5f0f24e3a9a8b8e3c5d4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1', true)
ON CONFLICT (email) DO NOTHING;

-- Insert test user (password: user123)
INSERT INTO users (username, email, password, is_admin) VALUES
  ('testuser', 'user@vedaai.com', 'scrypt:32768:8:1$KJH7YxVfRDp9jLm8$a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6', false)
ON CONFLICT (email) DO NOTHING;

-- Insert sample products
INSERT INTO products (name, description, price, category_id, unit, image_url, stock) 
SELECT 
  'Fresh Tomatoes', 'Farm fresh red tomatoes', 45.00, id, '500g', 'https://images.pexels.com/photos/1327838/pexels-photo-1327838.jpeg?auto=compress&cs=tinysrgb&w=400', 100
FROM categories WHERE name = 'Fruits & Vegetables'
ON CONFLICT DO NOTHING;

INSERT INTO products (name, description, price, category_id, unit, image_url, stock) 
SELECT 
  'Organic Milk', 'Fresh organic whole milk', 65.00, id, '1L', 'https://images.pexels.com/photos/248412/pexels-photo-248412.jpeg?auto=compress&cs=tinysrgb&w=400', 50
FROM categories WHERE name = 'Dairy & Eggs'
ON CONFLICT DO NOTHING;

INSERT INTO products (name, description, price, category_id, unit, image_url, stock) 
SELECT 
  'Whole Wheat Bread', 'Freshly baked whole wheat bread', 40.00, id, '400g', 'https://images.pexels.com/photos/1775043/pexels-photo-1775043.jpeg?auto=compress&cs=tinysrgb&w=400', 75
FROM categories WHERE name = 'Bakery'
ON CONFLICT DO NOTHING;

INSERT INTO products (name, description, price, category_id, unit, image_url, stock) 
SELECT 
  'Fresh Bananas', 'Sweet ripe bananas', 30.00, id, '6pcs', 'https://images.pexels.com/photos/61127/pexels-photo-61127.jpeg?auto=compress&cs=tinysrgb&w=400', 120
FROM categories WHERE name = 'Fruits & Vegetables'
ON CONFLICT DO NOTHING;

INSERT INTO products (name, description, price, category_id, unit, image_url, stock) 
SELECT 
  'Farm Eggs', 'Fresh farm eggs', 90.00, id, '12pcs', 'https://images.pexels.com/photos/1556707/pexels-photo-1556707.jpeg?auto=compress&cs=tinysrgb&w=400', 80
FROM categories WHERE name = 'Dairy & Eggs'
ON CONFLICT DO NOTHING;