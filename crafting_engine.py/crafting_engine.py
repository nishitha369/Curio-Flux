import json
from app import app, db, Project, Item, User

print("⛏️ Loading Minecraft Data Files...")

# 1. Load the JSON Data you uploaded
with open('items.json', 'r') as f:
    items_data = json.load(f)

with open('recipes.json', 'r') as f:
    recipes_data = json.load(f)

# 2. Build our Translators
id_to_name = {str(item['id']): item['displayName'] for item in items_data}
name_to_id = {item['displayName'].lower(): str(item['id']) for item in items_data}

def parse_recipe(item_id):
    """Looks at recipes.json and counts the exact ingredients needed."""
    item_id_str = str(item_id)
    if item_id_str not in recipes_data:
        return None # It's a raw material (like Wood or Iron Ore)
    
    # Grab the first valid recipe for this item
    recipe = recipes_data[item_id_str][0] 
    ingredients = {}
    
    # Check 'inShape' (Crafting Grid)
    if 'inShape' in recipe:
        for row in recipe['inShape']:
            for ing_id in row:
                if ing_id and ing_id != 0: # 0 is usually Air
                    str_id = str(ing_id)
                    ingredients[str_id] = ingredients.get(str_id, 0) + 1
                    
    # Check 'ingredients' (Shapeless crafting)
    elif 'ingredients' in recipe:
        for ing_id in recipe['ingredients']:
            if ing_id and ing_id != 0:
                str_id = str(ing_id)
                ingredients[str_id] = ingredients.get(str_id, 0) + 1
                
    # How many does this yield? (e.g. 1 log = 4 planks)
    yield_amount = recipe['result'].get('count', 1)
    
    return {"ingredients": ingredients, "yield": yield_amount}

def build_project_tree(project_id, item_id, target_quantity=1, parent_db_id=None):
    """Recursively adds items to the database based on the crafting tree."""
    item_name = id_to_name.get(str(item_id), f"Unknown Item ({item_id})")
    
    # 1. Add this item to the database
    new_db_item = Item(
        project_id=project_id,
        item_name=item_name,
        quantity_required=target_quantity,
        quantity_collected=0,
        parent_item_id=parent_db_id
    )
    db.session.add(new_db_item)
    db.session.commit()
    
    # 2. Check if it has a recipe to break down further
    recipe_info = parse_recipe(item_id)
    
    if recipe_info:
        # Calculate how many TIMES we need to craft this recipe
        crafts_needed = (target_quantity + recipe_info['yield'] - 1) // recipe_info['yield'] 
        
        # Add all ingredients as child items
        for ing_id, amount_per_craft in recipe_info['ingredients'].items():
            total_ing_needed = amount_per_craft * crafts_needed
            build_project_tree(project_id, ing_id, total_ing_needed, new_db_item.id)

# --- RUN THE SEED SCRIPT ---
def generate_project(target_item_name, username="SystemAdmin"):
    with app.app_context():
        db.create_all() # Ensure DB is ready
        
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(username=username, role="Planner")
            db.session.add(user)
            db.session.commit()

        target_id = name_to_id.get(target_item_name.lower())
        if not target_id:
            print(f"❌ Error: Could not find '{target_item_name}' in items.json!")
            return

        proj = Project(name=target_item_name.title(), creator_id=user.id)
        db.session.add(proj)
        db.session.commit()
        
        print(f"🏗️ Generating dependency tree for: {target_item_name.title()}...")
        build_project_tree(project_id=proj.id, item_id=target_id, target_quantity=1)
        print(f"✅ Success! Project '{target_item_name.title()}' loaded into database.")

if __name__ == '__main__':
    # Generates a Beacon project automatically!
    generate_project("Beacon")