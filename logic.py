# logic.py

def get_item_status(item_id, Item_Model):
    """
    Recursively checks if all dependencies for an item are met.
    We pass the 'Item_Model' to avoid circular imports with app.py.
    """
    item = Item_Model.query.get(item_id)
    if not item: 
        return "Error"
    
    # Get all sub-items that this item depends on (the children)
    dependencies = Item_Model.query.filter_by(parent_item_id=item_id).all()
    
    # Base Case: If it has no dependencies, it's a raw resource (like Sand or Logs)
    if not dependencies:
        return "Ready" if item.quantity_collected >= item.quantity_required else "Pending"

    # Recursive Case: If it has dependencies, ensure all children are 'Ready'
    for dep in dependencies:
        # Notice we pass Item_Model back into the function here
        if get_item_status(dep.id, Item_Model) != "Ready":
            return "Blocked" # This is our Bottleneck!
            
    return "Ready"


def calculate_overall_progress(project_id, Item_Model):
    """
    Calculates the completion percentage of a specific project based on total items.
    """
    items = Item_Model.query.filter_by(project_id=project_id).all()
    
    total_req = sum([i.quantity_required for i in items])
    total_col = sum([i.quantity_collected for i in items])
    
    # Prevent division by zero if a project has no items yet
    if total_req == 0:
        return 0
        
    progress = (total_col / total_req) * 100
    return round(progress, 2)