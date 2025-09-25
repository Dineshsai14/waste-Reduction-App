import os
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from sqlalchemy.orm import DeclarativeBase
from werkzeug.security import generate_password_hash, check_password_hash
from apscheduler.schedulers.background import BackgroundScheduler
import atexit


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)

# create the app
app = Flask(__name__)
# setup a secret key, required by sessions
app.secret_key = os.environ.get("SESSION_SECRET") or "waste-reduction-secret-key"
# configure the database with fallback
database_url = os.environ.get("DATABASE_URL")
if not database_url:
    # Fallback to SQLite for development if DATABASE_URL is not set
    database_url = "sqlite:///waste_reduction.db"

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# initialize the app with the extension
db.init_app(app)

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


# Define models inline to avoid circular imports
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    food_items = db.relationship('FoodItem', backref='user', lazy=True)
    notifications = db.relationship('Notification', backref='user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'


class FoodItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    purchase_date = db.Column(db.Date, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='active')  # active, consumed, wasted
    consumed_date = db.Column(db.DateTime)
    wasted_date = db.Column(db.DateTime)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    @property
    def days_until_expiry(self):
        delta = self.expiry_date - datetime.now().date()
        return delta.days
    
    @property
    def is_expired(self):
        return self.expiry_date < datetime.now().date()
    
    @property
    def is_expiring_soon(self):
        return 0 <= self.days_until_expiry <= 3
    
    def __repr__(self):
        return f'<FoodItem {self.name}>'


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50), nullable=False)  # expiry_warning, general
    read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Notification {self.message[:50]}>'

# Initialize scheduler for notifications
scheduler = BackgroundScheduler()
scheduler.start()
atexit.register(lambda: scheduler.shutdown())


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def check_expiring_items():
    """Background job to check for expiring items and send notifications"""
    with app.app_context():
        tomorrow = datetime.now() + timedelta(days=1)
        expiring_items = FoodItem.query.filter(
            FoodItem.expiry_date <= tomorrow,
            FoodItem.status == 'active'
        ).all()
        
        for item in expiring_items:
            notification = Notification(
                user_id=item.user_id,
                message=f"'{item.name}' expires on {item.expiry_date.strftime('%B %d, %Y')}",
                notification_type='expiry_warning'
            )
            db.session.add(notification)
        
        if expiring_items:
            db.session.commit()


# Schedule the background job to run daily
scheduler.add_job(
    func=check_expiring_items,
    trigger="interval",
    hours=24,
    id='expiry_check'
)


@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'error')
            return render_template('register.html')
        
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        flash('Registration successful!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    # Get user's food items
    items = FoodItem.query.filter_by(user_id=current_user.id, status='active').all()
    
    # Get expiring items (within 3 days)
    expiring_soon = FoodItem.query.filter(
        FoodItem.user_id == current_user.id,
        FoodItem.status == 'active',
        FoodItem.expiry_date <= datetime.now() + timedelta(days=3)
    ).all()
    
    # Get waste statistics
    wasted_items = FoodItem.query.filter_by(user_id=current_user.id, status='wasted').count()
    consumed_items = FoodItem.query.filter_by(user_id=current_user.id, status='consumed').count()
    
    # Get notifications
    notifications = Notification.query.filter_by(user_id=current_user.id, read=False).all()
    
    return render_template('dashboard.html', 
                         items=items, 
                         expiring_soon=expiring_soon,
                         wasted_items=wasted_items,
                         consumed_items=consumed_items,
                         notifications=notifications)


@app.route('/inventory')
@login_required
def inventory():
    items = FoodItem.query.filter_by(user_id=current_user.id, status='active').order_by(FoodItem.expiry_date).all()
    return render_template('inventory.html', items=items)


@app.route('/add_item', methods=['GET', 'POST'])
@login_required
def add_item():
    if request.method == 'POST':
        name = request.form['name']
        category = request.form['category']
        quantity = int(request.form['quantity'])
        unit = request.form['unit']
        purchase_date = datetime.strptime(request.form['purchase_date'], '%Y-%m-%d')
        expiry_date = datetime.strptime(request.form['expiry_date'], '%Y-%m-%d')
        
        item = FoodItem(
            name=name,
            category=category,
            quantity=quantity,
            unit=unit,
            purchase_date=purchase_date,
            expiry_date=expiry_date,
            user_id=current_user.id
        )
        
        db.session.add(item)
        db.session.commit()
        
        flash('Item added successfully!', 'success')
        return redirect(url_for('inventory'))
    
    return render_template('add_item.html')


@app.route('/update_item_status/<int:item_id>/<status>')
@login_required
def update_item_status(item_id, status):
    item = FoodItem.query.get_or_404(item_id)
    if item.user_id != current_user.id:
        flash('Unauthorized action', 'error')
        return redirect(url_for('inventory'))
    
    item.status = status
    if status == 'consumed':
        item.consumed_date = datetime.now()
    elif status == 'wasted':
        item.wasted_date = datetime.now()
    
    db.session.commit()
    flash(f'Item marked as {status}!', 'success')
    return redirect(url_for('inventory'))


@app.route('/recipes')
@login_required
def recipes():
    # Get user's active food items
    items = FoodItem.query.filter_by(user_id=current_user.id, status='active').all()
    
    # Simple recipe suggestions based on available ingredients
    ingredients = [item.name.lower() for item in items]
    
    suggested_recipes = []
    
    # Basic recipe matching logic
    recipes_db = [
        {'name': 'Vegetable Stir Fry', 'ingredients': ['vegetables', 'onion', 'garlic'], 'description': 'Quick and healthy vegetable stir fry'},
        {'name': 'Pasta Salad', 'ingredients': ['pasta', 'vegetables', 'cheese'], 'description': 'Fresh pasta salad with vegetables'},
        {'name': 'Fruit Smoothie', 'ingredients': ['banana', 'apple', 'milk'], 'description': 'Healthy fruit smoothie'},
        {'name': 'Sandwich', 'ingredients': ['bread', 'cheese', 'vegetables'], 'description': 'Simple and filling sandwich'},
        {'name': 'Soup', 'ingredients': ['vegetables', 'broth', 'onion'], 'description': 'Warm and comforting vegetable soup'}
    ]
    
    for recipe in recipes_db:
        matching_ingredients = sum(1 for ingredient in recipe['ingredients'] 
                                 if any(ingredient in available for available in ingredients))
        if matching_ingredients >= len(recipe['ingredients']) // 2:
            suggested_recipes.append({
                'recipe': recipe,
                'match_count': matching_ingredients
            })
    
    suggested_recipes.sort(key=lambda x: x['match_count'], reverse=True)
    
    return render_template('recipes.html', suggested_recipes=suggested_recipes, available_items=items)


@app.route('/shopping_list')
@login_required
def shopping_list():
    # Generate shopping list based on consumption patterns
    consumed_items = FoodItem.query.filter_by(user_id=current_user.id, status='consumed').all()
    
    # Simple logic to suggest frequently consumed items
    from collections import Counter
    item_names = [item.name for item in consumed_items]
    frequent_items = Counter(item_names).most_common(10)
    
    return render_template('shopping_list.html', frequent_items=frequent_items)


@app.route('/analytics')
@login_required
def analytics():
    # Get analytics data
    total_items = FoodItem.query.filter_by(user_id=current_user.id).count()
    wasted_items = FoodItem.query.filter_by(user_id=current_user.id, status='wasted').count()
    consumed_items = FoodItem.query.filter_by(user_id=current_user.id, status='consumed').count()
    
    waste_percentage = (wasted_items / total_items * 100) if total_items > 0 else 0
    
    # Get monthly waste data
    from sqlalchemy import extract
    monthly_waste = db.session.query(
        extract('month', FoodItem.wasted_date).label('month'),
        db.func.count(FoodItem.id).label('count')
    ).filter_by(user_id=current_user.id, status='wasted').group_by('month').all()
    
    return render_template('analytics.html',
                         total_items=total_items,
                         wasted_items=wasted_items,
                         consumed_items=consumed_items,
                         waste_percentage=waste_percentage,
                         monthly_waste=monthly_waste)


@app.route('/barcode_scanner')
@login_required
def barcode_scanner():
    # Simulated barcode scanner interface
    return render_template('barcode_scanner.html')


@app.route('/simulate_barcode', methods=['POST'])
@login_required
def simulate_barcode():
    barcode = request.json.get('barcode')
    
    # Simulate barcode lookup
    products = {
        '1234567890': {'name': 'Milk', 'category': 'Dairy'},
        '0987654321': {'name': 'Bread', 'category': 'Bakery'},
        '1111111111': {'name': 'Bananas', 'category': 'Fruits'},
        '2222222222': {'name': 'Chicken Breast', 'category': 'Meat'},
        '3333333333': {'name': 'Yogurt', 'category': 'Dairy'}
    }
    
    product = products.get(barcode, {'name': 'Unknown Product', 'category': 'Other'})
    return jsonify(product)


@app.route('/mark_notification_read/<int:notification_id>')
@login_required
def mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    if notification.user_id == current_user.id:
        notification.read = True
        db.session.commit()
    return redirect(url_for('dashboard'))


with app.app_context():
    db.create_all()


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)