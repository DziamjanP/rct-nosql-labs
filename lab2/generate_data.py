import json
import random
import uuid
import os

# ============ ДАННЫЕ BMW ============

BMW_MODELS = {
    "X5": {
        "trims": ["xDrive40i", "xDrive50i", "M50i", "M Competition"],
        "engines": ["3.0L TwinPower Turbo", "4.4L V8 TwinPower", "4.4L V8 M Performance"],
        "price_range": (8_000_000, 15_000_000)
    },
    "X3": {
        "trims": ["sDrive30i", "xDrive30i", "M40i"],
        "engines": ["2.0L TwinPower Turbo", "3.0L TwinPower Turbo"],
        "price_range": (5_500_000, 9_000_000)
    },
    "X7": {
        "trims": ["xDrive40i", "M60i", "Alpina XB7"],
        "engines": ["3.0L TwinPower Turbo", "4.4L V8 TwinPower"],
        "price_range": (11_000_000, 20_000_000)
    },
    "3 Series": {
        "trims": ["330i", "330e", "M340i"],
        "engines": ["2.0L TwinPower Turbo", "3.0L TwinPower Turbo"],
        "price_range": (4_000_000, 7_500_000)
    },
    "5 Series": {
        "trims": ["530i", "530e", "M550i"],
        "engines": ["2.0L TwinPower Turbo", "3.0L TwinPower Turbo", "4.4L V8"],
        "price_range": (6_000_000, 11_000_000)
    },
    "7 Series": {
        "trims": ["740i", "750e", "M760e"],
        "engines": ["3.0L TwinPower Turbo", "4.4L V8 Hybrid"],
        "price_range": (12_000_000, 22_000_000)
    },
    "M3": {
        "trims": ["M3 Competition", "M3 CS"],
        "engines": ["3.0L S58 TwinPower Turbo"],
        "price_range": (9_000_000, 13_000_000)
    },
    "M5": {
        "trims": ["M5 Competition", "M5 CS"],
        "engines": ["4.4L S63 V8 TwinPower"],
        "price_range": (13_000_000, 18_000_000)
    },
    "i4": {
        "trims": ["eDrive40", "M50"],
        "engines": ["Electric 250 kW", "Electric 400 kW"],
        "price_range": (5_500_000, 9_500_000)
    },
    "iX": {
        "trims": ["xDrive40", "xDrive50", "M60"],
        "engines": ["Electric 240 kW", "Electric 385 kW", "Electric 455 kW"],
        "price_range": (9_000_000, 14_000_000)
    }
}

BMW_COLORS = [
    "Black Sapphire", "Alpine White", "Mineral White",
    "Carbon Black", "Phytonic Blue", "Brooklyn Grey",
    "Toronto Red", "Isle of Man Green", "Frozen Grey",
    "Dravit Grey", "Skyscraper Grey", "Portimao Blue"
]

def generate_cars(n):
    """Генерация автомобилей BMW"""
    cars = []
    model_names = list(BMW_MODELS.keys())
    
    for _ in range(n):
        model = random.choice(model_names)
        model_data = BMW_MODELS[model]
        
        trim = random.choice(model_data["trims"])
        engine = random.choice(model_data["engines"])
        year = random.randint(2018, 2025)
        color = random.choice(BMW_COLORS)
        
        # Цена зависит от года (старше — дешевле)
        base_price = random.uniform(*model_data["price_range"])
        age_discount = (2025 - year) * 0.05
        price = round(base_price * (1 - age_discount), 2)
        
        # 90% машин доступны
        is_available = random.random() > 0.1
        
        car_id = f"bmw-{model.lower().replace(' ', '-')}-{year}-{uuid.uuid4().hex[:6]}"
        
        cars.append({
            "car_id": car_id,
            "model": model,
            "trim": trim,
            "year": year,
            "price": price,
            "color": color,
            "engine": engine,
            "is_available": is_available
        })
    
    return cars

def save_data(data, name, output_dir="data"):
    os.makedirs(output_dir, exist_ok=True)
    with open(f"{output_dir}/{name}.json", "w") as f:
        json.dump(data, f, indent=2)
    print(f"Saved {len(data)} {name}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--cars", type=int, default=10000)
    args = parser.parse_args()
    
    print(f"Generating {args.cars} BMW cars...")
    cars = generate_cars(args.cars)
    save_data(cars, "cars")
    
    # Статистика
    print("\n=== Statistics ===")
    models_count = {}
    for car in cars:
        models_count[car["model"]] = models_count.get(car["model"], 0) + 1
    
    print("Cars by model:")
    for model, count in sorted(models_count.items(), key=lambda x: -x[1]):
        print(f"  {model}: {count}")
    
    print(f"\nTotal: {len(cars)} cars")
    print("Data generation complete!")
