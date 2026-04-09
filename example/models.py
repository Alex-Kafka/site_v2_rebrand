from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    orders = db.relationship('Order', backref='user', lazy=True)


class TShirtModel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    base_price = db.Column(db.Float, nullable=False)
    colors = db.relationship('TShirtColor', backref='model', lazy=True)


class TShirtColor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    model_id = db.Column(db.Integer, db.ForeignKey('t_shirt_model.id'), nullable=False)
    color_name = db.Column(db.String(50), nullable=False)
    color_code = db.Column(db.String(7), nullable=False)  # HEX код
    color_rgb = db.Column(db.String(20))  # RGB значения
    image_path = db.Column(db.String(200), nullable=False)
    sizes = db.relationship('TShirtSize', backref='color', lazy=True)


class TShirtSize(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    color_id = db.Column(db.Integer, db.ForeignKey('t_shirt_color.id'), nullable=False)
    size_name = db.Column(db.String(10), nullable=False)  # S, M, L, XL, XXL
    quantity = db.Column(db.Integer, default=0)
    print_compatibility = db.relationship('PrintCompatibility', backref='size', lazy=True)


class Print(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    image_path = db.Column(db.String(200))
    price_extra = db.Column(db.Float, default=0.0)
    is_custom = db.Column(db.Boolean, default=False)
    compatibilities = db.relationship('PrintCompatibility', backref='print', lazy=True)


class PrintCompatibility(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    print_id = db.Column(db.Integer, db.ForeignKey('print.id'), nullable=False)
    size_id = db.Column(db.Integer, db.ForeignKey('t_shirt_size.id'), nullable=False)
    color_name = db.Column(db.String(50))
    is_compatible = db.Column(db.Boolean, default=True)


class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    session_id = db.Column(db.String(100))
    size_id = db.Column(db.Integer, db.ForeignKey('t_shirt_size.id'), nullable=False)
    print_id = db.Column(db.Integer, db.ForeignKey('print.id'), nullable=True)
    custom_design_path = db.Column(db.String(200))
    canvas_image = db.Column(db.Text)  # Сохраняем готовое изображение
    design_position = db.Column(db.Text)  # Сохраняем позицию дизайна JSON
    quantity = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    size = db.relationship('TShirtSize')
    print = db.relationship('Print')


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='pending')
    customer_name = db.Column(db.String(100))
    customer_email = db.Column(db.String(120))
    customer_phone = db.Column(db.String(20))
    customer_address = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    size_id = db.Column(db.Integer, db.ForeignKey('t_shirt_size.id'))
    print_id = db.Column(db.Integer, db.ForeignKey('print.id'))
    custom_design_path = db.Column(db.String(200))
    quantity = db.Column(db.Integer, nullable=False)
    price_at_time = db.Column(db.Float, nullable=False)

    size = db.relationship('TShirtSize')
    print = db.relationship('Print')