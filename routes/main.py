from flask import Blueprint, render_template
from models import Product

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    recommended_products = Product.query.filter_by(is_recommended=True).limit(4).all()
    recent_products = Product.query.order_by(Product.created_at.desc()).limit(4).all()
    return render_template('main/index.html', recommended=recommended_products, recent=recent_products)
