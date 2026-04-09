from app import app, db
from models import TShirtModel, TShirtColor, TShirtSize, Print, PrintCompatibility
import os
import sys


def init_database():
    try:
        with app.app_context():
            # Создаем папки для изображений
            os.makedirs('static/images/tshirts', exist_ok=True)
            os.makedirs('static/images/prints', exist_ok=True)
            os.makedirs('uploads/designs', exist_ok=True)

            # Удаляем старые таблицы
            db.drop_all()
            print("✅ Старые таблицы удалены")

            # Создаем новые таблицы
            db.create_all()
            print("✅ Новые таблицы созданы")

            # Добавляем модели футболок
            models = [
                TShirtModel(name="Classic Fit", description="Классическая футболка прямого кроя", base_price=990),
                TShirtModel(name="Slim Fit", description="Облегающая футболка", base_price=1090),
                TShirtModel(name="Oversize", description="Свободная футболка оверсайз", base_price=1290),
            ]
            db.session.add_all(models)
            db.session.flush()
            print(f"✅ Добавлено {len(models)} моделей футболок")

            # Добавляем цвета для каждой модели
            colors_data = []
            for model in models:
                colors_data.extend([
                    {'model_id': model.id, 'color_name': 'Белый', 'color_code': '#FFFFFF', 'color_rgb': '255,255,255',
                     'image_path': f'static/images/tshirt_white.png'},
                    {'model_id': model.id, 'color_name': 'Черный', 'color_code': '#000000', 'color_rgb': '0,0,0',
                     'image_path': f'static/images/tshirt_black.png'},
                    {'model_id': model.id, 'color_name': 'Красный', 'color_code': '#FF0000', 'color_rgb': '255,0,0',
                     'image_path': f'static/images/tshirt_red.png'},
                    {'model_id': model.id, 'color_name': 'Синий', 'color_code': '#0000FF', 'color_rgb': '0,0,255',
                     'image_path': f'static/images/tshirt_blue.png'},
                    {'model_id': model.id, 'color_name': 'Зеленый', 'color_code': '#00FF00', 'color_rgb': '0,255,0',
                     'image_path': f'static/images/tshirt_green.png'},
                    {'model_id': model.id, 'color_name': 'Желтый', 'color_code': '#FFFF00', 'color_rgb': '255,255,0',
                     'image_path': f'static/images/tshirt_yellow.png'},
                    {'model_id': model.id, 'color_name': 'Серый', 'color_code': '#808080', 'color_rgb': '128,128,128',
                     'image_path': f'static/images/tshirt_gray.png'},
                    {'model_id': model.id, 'color_name': 'Темно-синий', 'color_code': '#000080', 'color_rgb': '0,0,128',
                     'image_path': f'static/images/tshirt_navy.png'},
                    {'model_id': model.id, 'color_name': 'Бордовый', 'color_code': '#800020', 'color_rgb': '128,0,32',
                     'image_path': f'static/images/tshirt_burgundy.png'},
                ])

            colors = []
            for color_data in colors_data:
                color = TShirtColor(**color_data)
                db.session.add(color)
                db.session.flush()
                colors.append(color)

                # Добавляем размеры для каждого цвета
                sizes = ['XS', 'S', 'M', 'L', 'XL', 'XXL']
                for size_name in sizes:
                    size = TShirtSize(color_id=color.id, size_name=size_name, quantity=50)
                    db.session.add(size)

            print(f"✅ Добавлено {len(colors)} цветов и соответствующие размеры")

            # Добавляем принты
            prints = [
                Print(name="Логотип", description="Классический логотип", image_path="static/images/prints/logo.png",
                      price_extra=200),
                Print(name="Графический дизайн", description="Современный графический принт",
                      image_path="static/images/prints/graphic.png", price_extra=350),
                Print(name="Фотопринт", description="Высококачественная фотопечать",
                      image_path="static/images/prints/photo.png", price_extra=500),
                Print(name="Текст", description="Любой текст на выбор", image_path="static/images/prints/text.png",
                      price_extra=150),
                Print(name="Абстракция", description="Яркий абстрактный рисунок",
                      image_path="static/images/prints/abstract.png", price_extra=400),
                Print(name="Аниме", description="Популярные аниме персонажи",
                      image_path="static/images/prints/anime.png", price_extra=450),
            ]
            db.session.add_all(prints)
            db.session.flush()
            print(f"✅ Добавлено {len(prints)} принтов")

            # Добавляем совместимость принтов с размерами
            all_sizes = TShirtSize.query.all()
            compatibility_count = 0
            for size in all_sizes:
                for print_item in prints:
                    # Для светлых футболок подходят все принты
                    # Для темных - только некоторые
                    if size.color.color_name in ['Белый', 'Желтый', 'Серый']:
                        compat = PrintCompatibility(
                            print_id=print_item.id,
                            size_id=size.id,
                            color_name=size.color.color_name,
                            is_compatible=True
                        )
                    else:
                        # На темные футболки не подходят светлые принты и фотопринт
                        is_compatible = print_item.name != "Фотопринт" and print_item.name != "Графический дизайн"
                        compat = PrintCompatibility(
                            print_id=print_item.id,
                            size_id=size.id,
                            color_name=size.color.color_name,
                            is_compatible=is_compatible
                        )
                    db.session.add(compat)
                    compatibility_count += 1

            db.session.commit()
            print(f"✅ Добавлено {compatibility_count} записей совместимости")
            print("\n" + "=" * 50)
            print("🎉 БАЗА ДАННЫХ УСПЕШНО ИНИЦИАЛИЗИРОВАНА!")
            print("=" * 50)
            print("\nТеперь вы можете запустить приложение командой: python app.py")
            print("И откройте в браузере: http://localhost:5000")

    except Exception as e:
        print(f"❌ Ошибка при инициализации базы данных: {e}")
        db.session.rollback()
        sys.exit(1)


if __name__ == '__main__':
    init_database()