import os
from werkzeug.utils import secure_filename
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from models import Product, Cart, CartItem, Order, OrderItem, db

shop_bp = Blueprint('shop', __name__)

@shop_bp.route('/products')
def all_products():
    products = Product.query.all()
    return render_template('shop/products.html', products=products)

@shop_bp.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template('shop/product_detail.html', product=product)

@shop_bp.route('/add_to_cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    quantity = int(request.form.get('quantity', 1))
    
    if product.stock < quantity:
        flash(f'สินค้ามีไม่เพียงพอ คงเหลือ {product.stock} ชิ้น', 'warning')
        return redirect(url_for('shop.product_detail', product_id=product.id))
    
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    if not cart:
        cart = Cart(user_id=current_user.id)
        db.session.add(cart)
        db.session.commit()
    
    cart_item = CartItem.query.filter_by(cart_id=cart.id, product_id=product.id).first()
    
    if cart_item:
        if cart_item.quantity + quantity > product.stock:
            flash(f'ไม่สามารถเพิ่มอีก {quantity} ชิ้นได้ คุณมีในตะกร้าแล้ว {cart_item.quantity} ชิ้น และสินค้าเหลือ {product.stock} ชิ้น', 'warning')
        else:
            cart_item.quantity += quantity
            db.session.commit()
            flash('อัปเดตตะกร้าสินค้าแล้ว', 'success')
    else:
        new_item = CartItem(cart_id=cart.id, product_id=product.id, quantity=quantity)
        db.session.add(new_item)
        db.session.commit()
        flash('เพิ่มสินค้าลงตะกร้าแล้ว', 'success')
        
    return redirect(url_for('shop.cart'))

@shop_bp.route('/cart')
@login_required
def cart():
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    items = cart.items if cart else []
    total = sum(item.product.price * item.quantity for item in items)
    return render_template('shop/cart.html', items=items, total=total)

@shop_bp.route('/remove_from_cart/<int:item_id>', methods=['POST'])
@login_required
def remove_from_cart(item_id):
    item = CartItem.query.get_or_404(item_id)
    if item.cart.user_id == current_user.id:
        db.session.delete(item)
        db.session.commit()
        flash('ลบสินค้าออกจากตะกร้าแล้ว', 'info')
    return redirect(url_for('shop.cart'))

@shop_bp.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = Cart.query.filter_by(user_id=current_user.id).first()
    if not cart or not cart.items:
        flash('ตะกร้าสินค้าของคุณว่างเปล่า', 'warning')
        return redirect(url_for('shop.products'))
        
    items = cart.items
    total = sum(item.product.price * item.quantity for item in items)
    
    if request.method == 'POST':
        if 'payment_slip' not in request.files:
            flash('ไม่พบไฟล์สลิป', 'error')
            return redirect(request.url)
            
        file = request.files['payment_slip']
        if file.filename == '':
            flash('ไม่ได้เลือกไฟล์สลิป', 'error')
            return redirect(request.url)
            
        if file:
            filename = secure_filename(file.filename)
            # Make sure it's somewhat unique
            import time
            unique_filename = f"{int(time.time())}_{filename}"
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            
            # Create Order
            order = Order(user_id=current_user.id, total_amount=total, status='Pending', payment_slip=unique_filename)
            db.session.add(order)
            db.session.commit()
            
            # Move items from cart to order and deduct stock
            for item in cart.items:
                order_item = OrderItem(order_id=order.id, product_id=item.product_id, quantity=item.quantity, price_at_time=item.product.price)
                db.session.add(order_item)
                # Deduct stock
                item.product.stock -= item.quantity
                db.session.delete(item)
                
            db.session.commit()
            flash('สั่งซื้อสำเร็จ รอการตรวจสอบการชำระเงิน', 'success')
            return redirect(url_for('shop.history'))
            
    return render_template('shop/checkout.html', items=items, total=total)

@shop_bp.route('/history')
@login_required
def history():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('shop/history.html', orders=orders)
