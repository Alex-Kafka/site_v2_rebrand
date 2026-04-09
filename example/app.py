import os
import uuid
import json
import base64
import re
from datetime import datetime
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash, send_file
from werkzeug.utils import secure_filename
from PIL import Image
from models import db, User, TShirtModel, TShirtColor, TShirtSize, Print, PrintCompatibility, CartItem, Order, OrderItem
from config import Config
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, Line
from reportlab.graphics import renderPDF
import io

# Регистрация русских шрифтов
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os

# Пытаемся загрузить русский шрифт
try:
    # Пути к русским шрифтам в Windows
    font_paths = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/times.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/verdana.ttf"
    ]

    font_loaded = False
    for font_path in font_paths:
        if os.path.exists(font_path):
            pdfmetrics.registerFont(TTFont('RussianFont', font_path))
            font_loaded = True
            print(f"✅ Русский шрифт загружен: {font_path}")
            break

    if not font_loaded:
        print("⚠️ Русский шрифт не найден, будет использован стандартный")
except Exception as e:
    print(f"❌ Ошибка загрузки шрифта: {e}")

app = Flask(__name__)
app.config.from_object(Config)

# Инициализация базы данных
db.init_app(app)

# Создаем папки для загрузки
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/images/tshirts', exist_ok=True)
os.makedirs('static/images/prints', exist_ok=True)

print(f"📁 Папка для загрузок: {app.config['UPLOAD_FOLDER']}")
print(f"📁 Абсолютный путь: {os.path.abspath(app.config['UPLOAD_FOLDER'])}")

# Регистрируем русский шрифт
try:
    font_path = "C:/Windows/Fonts/arial.ttf"
    if os.path.exists(font_path):
        pdfmetrics.registerFont(TTFont('Arial', font_path))
        print("✅ Русский шрифт загружен")
    else:
        print("⚠️ Русский шрифт не найден")
except:
    print("⚠️ Русский шрифт не загружен")


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def save_custom_design(file):
    """Сохранение пользовательского дизайна"""
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        img = Image.open(file)
        img.thumbnail((800, 800))
        img.save(filepath, optimize=True, quality=85)
        return filepath
    return None


def get_session_id():
    """Получение ID сессии для гостей"""
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
    return session['session_id']


@app.context_processor
def utility_processor():
    def cart_count():
        session_id = get_session_id()
        user_id = session.get('user_id')
        if user_id:
            count = CartItem.query.filter_by(user_id=user_id).count()
        else:
            count = CartItem.query.filter_by(session_id=session_id).count()
        return count

    return dict(cart_count=cart_count)


@app.route('/')
def index():
    models = TShirtModel.query.all()
    prints = Print.query.filter_by(is_custom=False).limit(8).all()
    return render_template('index.html', models=models, prints=prints)


@app.route('/catalog')
def catalog():
    models = TShirtModel.query.all()

    # Получаем уникальные цвета для фильтра (только уникальные названия)
    from sqlalchemy import distinct
    unique_color_names = db.session.query(distinct(TShirtColor.color_name)).order_by(TShirtColor.color_name).all()

    unique_colors = []
    for color_name_tuple in unique_color_names:
        color_name = color_name_tuple[0]
        color = TShirtColor.query.filter_by(color_name=color_name).first()
        if color:
            unique_colors.append({
                'id': color.id,
                'color_name': color.color_name,
                'color_code': color.color_code
            })

    # Получаем параметры фильтрации
    model_id = request.args.get('model', type=int)
    color_id = request.args.get('color', type=int)

    # Строим запрос для товаров
    query = TShirtColor.query

    # Фильтруем по модели если выбрана
    if model_id:
        query = query.filter_by(model_id=model_id)

    # Фильтруем по цвету если выбран
    if color_id:
        # Получаем название выбранного цвета
        selected_color = TShirtColor.query.get(color_id)
        if selected_color:
            # Ищем все товары с таким названием цвета (для всех моделей)
            query = query.filter_by(color_name=selected_color.color_name)

    colors_filtered = query.all()

    return render_template('catalog.html',
                           models=models,
                           all_colors=unique_colors,
                           colors=colors_filtered,
                           selected_model=model_id,
                           selected_color=color_id)

@app.route('/product/<int:color_id>')
def product_detail(color_id):
    color = TShirtColor.query.get_or_404(color_id)
    sizes = TShirtSize.query.filter_by(color_id=color_id).all()
    prints = Print.query.filter_by(is_custom=False).all()
    models = TShirtModel.query.all()
    for size in sizes:
        compatible_prints = []
        for p in prints:
            compat = PrintCompatibility.query.filter_by(
                print_id=p.id, size_id=size.id).first()
            if compat and compat.is_compatible:
                compatible_prints.append(p)
        size.compatible_prints = compatible_prints
    return render_template('product_detail.html',
                           color=color, sizes=sizes, prints=prints, models=models)


@app.route('/get_model_price')
def get_model_price():
    model_id = request.args.get('model_id', type=int)
    model = TShirtModel.query.get(model_id)
    if model:
        return jsonify({'price': model.base_price})
    return jsonify({'price': 0})


@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    size_id = request.form.get('size_id', type=int)
    print_id = request.form.get('print_id', type=int)
    quantity = request.form.get('quantity', type=int, default=1)
    canvas_image = request.form.get('canvas_image')
    custom_design_data = request.form.get('custom_design_data')
    design_position = request.form.get('design_position')

    custom_path = None
    saved_canvas_image = None

    if canvas_image:
        try:
            img_data = re.sub('^data:image/png;base64,', '', canvas_image)
            img_bytes = base64.b64decode(img_data)
            filename = f"canvas_{uuid.uuid4().hex}.png"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            with open(filepath, 'wb') as f:
                f.write(img_bytes)
            saved_canvas_image = filename
        except Exception as e:
            print(f"❌ Ошибка сохранения canvas: {e}")

    if custom_design_data and custom_design_data.startswith('data:image'):
        try:
            img_data = re.sub('^data:image/(png|jpg|jpeg);base64,', '', custom_design_data)
            img_bytes = base64.b64decode(img_data)
            filename = f"design_{uuid.uuid4().hex}.png"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            with open(filepath, 'wb') as f:
                f.write(img_bytes)
            custom_path = filename
        except Exception as e:
            print(f"❌ Ошибка сохранения дизайна: {e}")

    session_id = get_session_id()
    user_id = session.get('user_id')

    cart_item = CartItem(
        user_id=user_id,
        session_id=session_id if not user_id else None,
        size_id=size_id,
        print_id=print_id if print_id and print_id != '' else None,
        custom_design_path=custom_path,
        canvas_image=saved_canvas_image,
        design_position=design_position,
        quantity=quantity
    )

    db.session.add(cart_item)
    db.session.commit()
    flash('Товар добавлен в корзину!', 'success')
    return redirect(url_for('cart'))


@app.route('/cart')
def cart():
    session_id = get_session_id()
    user_id = session.get('user_id')

    if user_id:
        cart_items = CartItem.query.filter_by(user_id=user_id).all()
    else:
        cart_items = CartItem.query.filter_by(session_id=session_id).all()

    total = 0
    for item in cart_items:
        if item.size and item.size.color:
            item.price = item.size.color.model.base_price
            if item.print:
                item.price += item.print.price_extra
            if item.custom_design_path:
                item.price += 300
            item.subtotal = item.price * item.quantity
            total += item.subtotal

    # Получаем order_id из session если есть (после оформления заказа)
    order_id = session.get('last_order_id')

    return render_template('cart.html', cart_items=cart_items, total=total, order_id=order_id)

@app.route('/update_cart', methods=['POST'])
def update_cart():
    item_id = request.form.get('item_id', type=int)
    quantity = request.form.get('quantity', type=int)
    action = request.form.get('action')
    cart_item = CartItem.query.get_or_404(item_id)
    if action == 'remove':
        db.session.delete(cart_item)
    elif quantity and quantity > 0:
        cart_item.quantity = quantity
    db.session.commit()
    return redirect(url_for('cart'))


@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    session_id = get_session_id()
    user_id = session.get('user_id')
    if user_id:
        cart_items = CartItem.query.filter_by(user_id=user_id).all()
    else:
        cart_items = CartItem.query.filter_by(session_id=session_id).all()
    if not cart_items:
        flash('Корзина пуста', 'warning')
        return redirect(url_for('catalog'))
    if request.method == 'POST':
        customer_name = request.form.get('name')
        customer_email = request.form.get('email')
        customer_phone = request.form.get('phone')
        customer_address = request.form.get('address')
        total = 0
        for item in cart_items:
            price = item.size.color.model.base_price
            if item.print:
                price += item.print.price_extra
            if item.custom_design_path:
                price += 300
            total += price * item.quantity
        order_number = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
        order = Order(
            user_id=user_id,
            order_number=order_number,
            total_amount=total,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            customer_address=customer_address,
            status='pending'
        )
        db.session.add(order)
        db.session.flush()
        for item in cart_items:
            price = item.size.color.model.base_price
            if item.print:
                price += item.print.price_extra
            if item.custom_design_path:
                price += 300
            order_item = OrderItem(
                order_id=order.id,
                size_id=item.size_id,
                print_id=item.print_id,
                custom_design_path=item.custom_design_path,
                quantity=item.quantity,
                price_at_time=price
            )
            db.session.add(order_item)
            item.size.quantity -= item.quantity
            db.session.add(item.size)
        for item in cart_items:
            db.session.delete(item)
        db.session.commit()
        flash(f'Заказ #{order_number} успешно оформлен!', 'success')
        return redirect(url_for('order_success', order_id=order.id))
    total = 0
    for item in cart_items:
        price = item.size.color.model.base_price
        if item.print:
            price += item.print.price_extra
        if item.custom_design_path:
            price += 300
        item.price = price
        item.subtotal = price * item.quantity
        total += item.subtotal
    return render_template('checkout.html', cart_items=cart_items, total=total)


@app.route('/order_success/<int:order_id>')
def order_success(order_id):
    order = Order.query.get_or_404(order_id)
    return render_template('order_success.html', order=order)


@app.route('/get_tshirt_preview')
def get_tshirt_preview():
    color_id = request.args.get('color_id', type=int)
    print_id = request.args.get('print_id', type=int)
    color = TShirtColor.query.get(color_id)
    tshirt_print = Print.query.get(print_id) if print_id else None
    return jsonify({
        'tshirt_image': color.image_path if color else None,
        'print_image': tshirt_print.image_path if tshirt_print else None
    })


@app.route('/check_compatibility')
def check_compatibility():
    size_id = request.args.get('size_id', type=int)
    print_id = request.args.get('print_id', type=int)
    if not size_id or not print_id:
        return jsonify({'compatible': False})
    compatibility = PrintCompatibility.query.filter_by(
        size_id=size_id, print_id=print_id).first()
    return jsonify({'compatible': compatibility and compatibility.is_compatible})


@app.route('/get_design_data/<int:item_id>')
def get_design_data(item_id):
    cart_item = CartItem.query.get_or_404(item_id)
    data = {
        'color': cart_item.size.color.color_name.lower(),
        'design_image': None,
        'design_position': None,
        'canvas_image': None
    }
    if cart_item.canvas_image:
        data['canvas_image'] = url_for('static', filename=f"uploads/designs/{cart_item.canvas_image}")
    if cart_item.custom_design_path:
        data['design_image'] = url_for('static', filename=f"uploads/designs/{cart_item.custom_design_path}")
    if cart_item.design_position:
        try:
            data['design_position'] = json.loads(cart_item.design_position)
        except:
            pass
    return jsonify(data)


@app.route('/download_receipt/<int:order_id>')
def download_receipt(order_id):
    """Скачать красивый чек заказа в PDF"""
    order = Order.query.get_or_404(order_id)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                           rightMargin=15*mm, leftMargin=15*mm,
                           topMargin=20*mm, bottomMargin=20*mm)

    # Создаем стили с русским шрифтом
    styles = getSampleStyleSheet()

    # Определяем шрифт
    font_name = 'RussianFont' if 'RussianFont' in pdfmetrics._fonts else 'Helvetica'

    # Создаем стили
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=28,
        textColor=colors.HexColor('#2c3e50'),
        alignment=1,
        spaceAfter=20,
        fontName=font_name
    )

    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor('#7f8c8d'),
        alignment=1,
        spaceAfter=30,
        fontName=font_name
    )

    section_style = ParagraphStyle(
        'Section',
        parent=styles['Heading4'],
        fontSize=14,
        textColor=colors.HexColor('#2980b9'),
        spaceAfter=10,
        spaceBefore=15,
        fontName=font_name
    )

    normal_style = ParagraphStyle(
        'Normal',
        parent=styles['Normal'],
        fontSize=10,
        fontName=font_name
    )

    info_style = ParagraphStyle(
        'Info',
        parent=normal_style,
        fontSize=9,
        textColor=colors.HexColor('#7f8c8d'),
        fontName=font_name
    )

    total_style = ParagraphStyle(
        'Total',
        parent=normal_style,
        fontSize=14,
        textColor=colors.HexColor('#e74c3c'),
        alignment=2,
        fontName=font_name
    )

    footer_style = ParagraphStyle(
        'Footer',
        parent=normal_style,
        fontSize=8,
        textColor=colors.HexColor('#95a5a6'),
        alignment=1,
        fontName=font_name
    )

    story = []

    # Логотип и заголовок
    story.append(Paragraph("ФУТБОЛКИ С ПРИНТАМИ", title_style))
    story.append(Paragraph("Официальный документ о покупке", header_style))
    story.append(Spacer(1, 5*mm))

    # Декоративная линия
    line = Drawing(170*mm, 1)
    line.add(Rect(0, 0, 170*mm, 1, fill=colors.HexColor('#3498db'), strokeWidth=0))
    story.append(line)
    story.append(Spacer(1, 5*mm))

    # Информация о заказе
    info_data = [
        ["Номер заказа:", order.order_number],
        ["Дата оформления:", order.created_at.strftime('%d.%m.%Y в %H:%M')],
        ["Статус:", "ОПЛАЧЕН" if order.status == 'paid' else "ОЖИДАЕТ ОПЛАТЫ"],
    ]

    info_table = Table(info_data, colWidths=[50*mm, 100*mm])
    info_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#34495e')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 8*mm))

    # Информация о клиенте
    story.append(Paragraph("ИНФОРМАЦИЯ О ПОЛУЧАТЕЛЕ", section_style))

    client_data = [
        ["ФИО:", order.customer_name],
        ["Email:", order.customer_email],
        ["Телефон:", order.customer_phone],
        ["Адрес доставки:", order.customer_address],
    ]

    client_table = Table(client_data, colWidths=[40*mm, 110*mm])
    client_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#7f8c8d')),
        ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#2c3e50')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(client_table)
    story.append(Spacer(1, 8*mm))

    # Таблица с товарами
    story.append(Paragraph("СОСТАВ ЗАКАЗА", section_style))

    table_data = [
        ['№', 'Товар', 'Размер', 'Принт', 'Кол-во', 'Цена', 'Сумма']
    ]

    for idx, item in enumerate(order.items, 1):
        product_name = f"{item.size.color.model.name} ({item.size.color.color_name})"
        size = item.size.size_name
        print_name = item.print.name if item.print else ("Свой дизайн" if item.custom_design_path else "—")
        price = item.price_at_time
        subtotal = price * item.quantity

        table_data.append([
            str(idx), product_name, size, print_name,
            str(item.quantity), f"{price:.2f} ₽", f"{subtotal:.2f} ₽"
        ])

    # Добавляем итоговую строку
    table_data.append(['', '', '', '', '', 'ИТОГО:', f"{order.total_amount:.2f} ₽"])

    table = Table(table_data, colWidths=[15*mm, 55*mm, 20*mm, 40*mm, 20*mm, 25*mm, 30*mm])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2980b9')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BACKGROUND', (0, 1), (-1, -2), colors.HexColor('#f8f9fa')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e8f4fc')),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('FONTSIZE', (0, 1), (-1, -2), 9),
        ('FONTSIZE', (0, -1), (-1, -1), 11),
        ('TEXTCOLOR', (5, -1), (6, -1), colors.HexColor('#e74c3c')),
        ('GRID', (0, 0), (-1, -2), 0.5, colors.HexColor('#bdc3c7')),
        ('BOX', (0, -1), (-1, -1), 1, colors.HexColor('#2980b9')),
    ]))

    story.append(table)
    story.append(Spacer(1, 10*mm))

    # Детали оплаты
    story.append(Paragraph("ДЕТАЛИ ОПЛАТЫ", section_style))

    payment_data = [
        ["Стоимость товаров:", f"{order.total_amount:.2f} ₽"],
        ["Доставка:", "Бесплатно"],
        ["Комиссия:", "0 ₽"],
        ["", ""],
        ["К ОПЛАТЕ:", f"{order.total_amount:.2f} ₽"],
    ]

    payment_table = Table(payment_data, colWidths=[100*mm, 50*mm])
    payment_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -3), 10),
        ('FONTSIZE', (0, -1), (-1, -1), 16),
        ('TEXTCOLOR', (0, -1), (1, -1), colors.HexColor('#e74c3c')),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, -1), (-1, -1), 15),
        ('BOTTOMPADDING', (0, -1), (-1, -1), 5),
    ]))
    story.append(payment_table)
    story.append(Spacer(1, 12*mm))

    # Условия
    story.append(Paragraph("УСЛОВИЯ ДОСТАВКИ И ОПЛАТЫ", section_style))

    terms = [
        "• Доставка осуществляется в течение 3-7 рабочих дней",
        "• Бесплатная доставка по всей России",
        "• Оплата наличными или картой при получении",
        "• Возврат товара в течение 14 дней при сохранении товарного вида",
        "• При получении заказа обязательно проверьте комплектацию"
    ]

    for term in terms:
        story.append(Paragraph(term, normal_style))

    story.append(Spacer(1, 10*mm))

    # QR код и спасибо
    story.append(Paragraph("Спасибо за покупку!", ParagraphStyle(
        'Thanks',
        parent=normal_style,
        fontSize=12,
        textColor=colors.HexColor('#27ae60'),
        alignment=1,
        spaceAfter=10,
        fontName=font_name
    )))

    story.append(Paragraph("Желаем приятного дня!", ParagraphStyle(
        'Thanks2',
        parent=normal_style,
        fontSize=10,
        textColor=colors.HexColor('#7f8c8d'),
        alignment=1,
        fontName=font_name
    )))

    # Футер
    story.append(Spacer(1, 15*mm))
    footer_line = Drawing(170*mm, 1)
    footer_line.add(Rect(0, 0, 170*mm, 1, fill=colors.HexColor('#bdc3c7'), strokeWidth=0))
    story.append(footer_line)
    story.append(Spacer(1, 3*mm))

    story.append(Paragraph("ФУТБОЛКИ С ПРИНТАМИ — ваш стиль, ваша идея", footer_style))
    story.append(Paragraph("www.yourshop.ru | support@yourshop.ru | +7 (999) 123-45-67", footer_style))

    # Строим PDF
    doc.build(story)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"receipt_{order.order_number}.pdf",
        mimetype='application/pdf'
    )

@app.route('/download_cart_receipt')
def download_cart_receipt():
    """Скачать предварительный чек корзины"""
    session_id = get_session_id()
    user_id = session.get('user_id')

    if user_id:
        cart_items = CartItem.query.filter_by(user_id=user_id).all()
    else:
        cart_items = CartItem.query.filter_by(session_id=session_id).all()

    if not cart_items:
        flash('Корзина пуста', 'warning')
        return redirect(url_for('cart'))

    # Рассчитываем итоговую сумму
    total = 0
    items_data = []

    for item in cart_items:
        price = item.size.color.model.base_price
        if item.print:
            price += item.print.price_extra
        if item.custom_design_path:
            price += 300
        subtotal = price * item.quantity
        total += subtotal

        items_data.append({
            'model': item.size.color.model.name,
            'color': item.size.color.color_name,
            'size': item.size.size_name,
            'print': item.print.name if item.print else ('Свой дизайн' if item.custom_design_path else '—'),
            'quantity': item.quantity,
            'price': price,
            'subtotal': subtotal
        })

    # Создаем PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            rightMargin=15 * mm, leftMargin=15 * mm,
                            topMargin=20 * mm, bottomMargin=20 * mm)

    styles = getSampleStyleSheet()
    story = []

    # Заголовок
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=28,
        textColor=colors.HexColor('#2c3e50'),
        alignment=1,
        spaceAfter=20
    )
    story.append(Paragraph("🧾 ПРЕДВАРИТЕЛЬНЫЙ ЧЕК", title_style))
    story.append(Paragraph("Корзина покупок", ParagraphStyle('Sub', parent=styles['Normal'], alignment=1)))
    story.append(Spacer(1, 10 * mm))

    # Дата
    story.append(Paragraph(f"Дата: {datetime.now().strftime('%d.%m.%Y в %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 8 * mm))

    # Таблица с товарами
    table_data = [
        ['№', 'Товар', 'Размер', 'Принт', 'Кол-во', 'Цена', 'Сумма']
    ]

    for idx, item in enumerate(items_data, 1):
        product_name = f"{item['model']} ({item['color']})"
        table_data.append([
            str(idx), product_name, item['size'], item['print'],
            str(item['quantity']), f"{item['price']:.2f} ₽", f"{item['subtotal']:.2f} ₽"
        ])

    table_data.append(['', '', '', '', '', 'ИТОГО:', f"{total:.2f} ₽"])

    table = Table(table_data, colWidths=[15 * mm, 55 * mm, 20 * mm, 40 * mm, 20 * mm, 25 * mm, 30 * mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2980b9')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('BACKGROUND', (0, 1), (-1, -2), colors.HexColor('#f8f9fa')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e8f4fc')),
        ('FONTSIZE', (0, -1), (-1, -1), 12),
        ('TEXTCOLOR', (5, -1), (6, -1), colors.HexColor('#e74c3c')),
        ('GRID', (0, 0), (-1, -2), 0.5, colors.HexColor('#bdc3c7')),
    ]))

    story.append(table)
    story.append(Spacer(1, 15 * mm))

    # Примечание
    story.append(Paragraph("<b>📌 Примечание:</b>", styles['Normal']))
    story.append(Paragraph("• Этот чек является предварительным", styles['Normal']))
    story.append(Paragraph("• Для оформления заказа нажмите кнопку 'Оформить заказ'", styles['Normal']))
    story.append(Spacer(1, 15 * mm))

    # Футер
    story.append(Paragraph("Спасибо за покупку!", ParagraphStyle('Thanks', parent=styles['Normal'], alignment=1)))
    story.append(
        Paragraph("© Футболки с принтами", ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=1)))

    doc.build(story)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"cart_receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
        mimetype='application/pdf'
    )


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5001)