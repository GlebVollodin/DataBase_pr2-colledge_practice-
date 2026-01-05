import sys
from urllib.parse import quote_plus
from sqlalchemy import create_engine, select, desc
from sqlalchemy.orm import Session
from sqlalchemy.ext.automap import automap_base
from sqlalchemy.exc import IntegrityError
from URL_password import DATABASE_URL

# --- 1. НАЛАШТУВАННЯ ПІДКЛЮЧЕННЯ ---
# Використовуємо той самий підхід з паролем, що й раніше
DATABASE_URL = f"{DATABASE_URL}"

engine = create_engine(DATABASE_URL, echo=False) # echo=False, щоб не засмічувати консоль

# --- 2. МАГІЯ AUTOMAP (Database-First) ---
print(">>> Читаємо структуру бази даних...")

Base = automap_base()
Base.prepare(autoload_with=engine)

# Перевіримо, які таблиці знайшов automap
print(f">>> Знайдені таблиці: {Base.classes.keys()}")

# Отримуємо посилання на автоматично створені класи
# Важливо: імена класів зазвичай збігаються з назвами таблиць
Category = Base.classes.categories
Product = Base.classes.products

# --- 3. ФУНКЦІЇ ---

def seed_data(session):
    """Наповнення бази тестовими даними"""
    # Перевіримо, чи порожня база
    if session.query(Category).count() > 0:
        print(">>> Дані вже існують, пропускаємо наповнення.")
        return

    print(">>> Додаємо категорії та товари...")
    
    cat_electronics = Category(name="Електроніка")
    cat_clothes = Category(name="Одяг")
    
    session.add_all([cat_electronics, cat_clothes])
    session.commit() # Комітимо, щоб отримати ID категорій

    # Зверніть увагу: automap створює колекцію product_collection (за назвою таблиці + _collection)
    # Але ми можемо додавати товари і класичним способом через category_id
    products = [
        Product(name="Ноутбук", price=25000.00, category_id=cat_electronics.id),
        Product(name="Смартфон", price=15000.00, category_id=cat_electronics.id),
        Product(name="Навушники", price=2000.00, category_id=cat_electronics.id),
        Product(name="Джинси", price=1200.00, category_id=cat_clothes.id),
        Product(name="Футболка", price=500.00, category_id=cat_clothes.id)
    ]
    session.add_all(products)
    session.commit()
    print(">>> Дані успішно додано!")

def get_products_by_category(session, category_name):
    """Вибір усіх товарів певної категорії"""
    print(f"\n>>> Товари в категорії '{category_name}':")
    
    # Використовуємо join, щоб знайти за назвою категорії
    stmt = (
        select(Product)
        .join(Category)
        .where(Category.name == category_name)
    )
    products = session.scalars(stmt).all()
    
    if not products:
        print("  (Товарів немає або категорія не існує)")
    
    for p in products:
        print(f"  - {p.name}: {p.price} грн")

def rename_category_safe(session, old_name, new_name):
    """Перейменування категорії з обробкою помилок (Rollback)"""
    print(f"\n>>> Спроба перейменувати '{old_name}' на '{new_name}'...")
    
    category = session.scalars(select(Category).where(Category.name == old_name)).first()
    if not category:
        print("  Категорію не знайдено.")
        return

    try:
        category.name = new_name
        session.commit()
        print("  Успішно перейменовано!")
    except IntegrityError:
        # Якщо така назва вже є (порушення UNIQUE constraint)
        session.rollback() # ВІДКОЧУЄМО ТРАНЗАКЦІЮ
        print(f"  ПОМИЛКА: Категорія з назвою '{new_name}' вже існує! Зміни скасовано.")

def get_most_expensive_products(session, limit_num=3):
    """Пошук найдорожчих товарів"""
    print(f"\n>>> Топ-{limit_num} найдорожчих товарів:")
    
    stmt = select(Product).order_by(desc(Product.price)).limit(limit_num)
    products = session.scalars(stmt).all()
    
    for p in products:
        print(f"  {p.name} - {p.price} грн")

# --- 4. ЗАПУСК ---
if __name__ == "__main__":
    with Session(engine) as session:
        # 1. Наповнення
        seed_data(session)
        
        # 2. Вибірка товарів
        get_products_by_category(session, "Електроніка")
        
        # 3. Успішне перейменування
        rename_category_safe(session, "Одяг", "Брендовий Одяг")
        
        # 4. Перейменування з помилкою (спробуємо назвати "Брендовий Одяг" іменем "Електроніка")
        # Це має викликати ROLLBACK
        rename_category_safe(session, "Брендовий Одяг", "Електроніка")
        
        # 5. Топ дорогих товарів
        get_most_expensive_products(session)