from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

# --- APP SETUP ---
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///craftchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'creeper_aw_man_123'
db = SQLAlchemy(app)


# --- DATABASE MODELS ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    role = db.Column(db.String(20), default='Miner') # Miner, Builder, Planner

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'))
    item_name = db.Column(db.String(100), nullable=False)
    quantity_required = db.Column(db.Integer, nullable=False)
    quantity_collected = db.Column(db.Integer, default=0)
    parent_item_id = db.Column(db.Integer, nullable=True) # For the dependency chain

class Contribution(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    item_name = db.Column(db.String(100))
    quantity = db.Column(db.Integer)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


# --- CORE LOGIC (THE BRAIN) ---
def get_item_status(item_id):
    """Recursively checks if all dependencies for an item are met."""
    item = Item.query.get(item_id)
    if not item: return "Error"
    
    dependencies = Item.query.filter_by(parent_item_id=item_id).all()
    
    # If no dependencies, check if the raw resource quantity is met
    if not dependencies:
        return "Ready" if item.quantity_collected >= item.quantity_required else "Pending"

    # If it has dependencies, ensure all children are 'Ready'
    for dep in dependencies:
        if get_item_status(dep.id) != "Ready":
            return "Blocked" # A Bottleneck!
            
    return "Ready"

def calculate_overall_progress(project_id):
    items = Item.query.filter_by(project_id=project_id).all()
    total_req = sum([i.quantity_required for i in items])
    total_col = sum([i.quantity_collected for i in items])
    return round((total_col / total_req) * 100, 2) if total_req > 0 else 0


# --- FRONTEND TEMPLATE ROUTES ---
@app.route('/')
def home():
    return render_template('login.html') 

@app.route('/register')
def register_page():
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/feed')
def feed():
    return render_template('feed.html')

@app.route('/enchant')
def enchant():
    return render_template('enchant.html')

@app.route('/command')
def command_center():
    return render_template('command_center.html')


# --- BACKEND API ENDPOINTS ---
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    
    # Prevent duplicate username crashes
    existing_user = User.query.filter_by(username=data.get('username')).first()
    if existing_user:
        return jsonify({"message": "Welcome back!", "user_id": existing_user.id})
    
    new_user = User(username=data.get('username'))
    db.session.add(new_user)
    db.session.commit()
    return jsonify({"message": "Player Initialized", "user_id": new_user.id})

@app.route('/api/projects', methods=['POST'])
def create_project():
    data = request.get_json()
    new_project = Project(name=data['name'], creator_id=data['user_id'])
    db.session.add(new_project)
    db.session.commit()
    return jsonify({"message": "Project Created!", "project_id": new_project.id})

@app.route('/api/contribute', methods=['POST'])
def contribute():
    data = request.get_json()
    
    # 1. Log the contribution to the activity feed
    new_log = Contribution(
        user_id=data['user_id'],
        item_name=data['item_name'],
        quantity=data['quantity']
    )
    db.session.add(new_log)
    
    # 2. Update the actual item progress in the database
    item = Item.query.filter_by(item_name=data['item_name']).first()
    if item:
        item.quantity_collected += data['quantity']
        
    db.session.commit()
    
    user = User.query.get(data['user_id'])
    return jsonify({
        "status": "Success",
        "player": user.username if user else "Unknown",
        "message": f"Added {data['quantity']}x {data['item_name']}"
    })

@app.route('/api/activity_feed', methods=['GET'])
def get_feed():
    logs = Contribution.query.order_by(Contribution.timestamp.desc()).limit(10).all()
    feed_data = []
    for log in logs:
        user = User.query.get(log.user_id)
        feed_data.append({
            "player": user.username if user else "Unknown",
            "item": log.item_name,
            "qty": log.quantity,
            "time": log.timestamp.strftime("%H:%M:%S")
        })
    return jsonify(feed_data)

@app.route('/api/project/<int:project_id>/status', methods=['GET'])
def project_status(project_id):
    items = Item.query.filter_by(project_id=project_id).all()
    bottlenecks = []
    
    for item in items:
        # If the item isn't finished yet...
        if item.quantity_collected < item.quantity_required:
            status = get_item_status(item.id)
            # If its sub-requirements ARE finished, it is the next active task!
            if status == "Pending": 
                bottlenecks.append({
                    "item": item.item_name,
                    "remaining": item.quantity_required - item.quantity_collected
                })

    return jsonify({
        "project_id": project_id,
        "active_bottlenecks": bottlenecks,
        "total_progress": calculate_overall_progress(project_id)
    })

@app.route('/api/project/<int:project_id>/items', methods=['GET'])
def get_project_items(project_id):
    """Returns all items in a project to dynamically build the dashboard UI."""
    items = Item.query.filter_by(project_id=project_id).all()
    item_list = []
    
    for item in items:
        status = get_item_status(item.id) if item.quantity_collected < item.quantity_required else "Completed"
        item_list.append({
            "id": item.id,
            "name": item.item_name,
            "required": item.quantity_required,
            "collected": item.quantity_collected,
            "status": status,
            "is_raw": Item.query.filter_by(parent_item_id=item.id).count() == 0
        })
        
    return jsonify(item_list)


# --- START THE SERVER ---
if __name__ == '__main__':
    with app.app_context():
        db.create_all() # This creates the craftchain.db file automatically
    print("🚀 CraftChain Server Booting Up... Ready for the Noobathon!")
    app.run(debug=True)