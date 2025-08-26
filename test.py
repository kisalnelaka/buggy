# Buggy Python code with multiple syntax errors for testing SyntaxFixer
# Simulates a simple inventory management system with intentional errors

def calculate_total(items, discount
    total = 0
    for item in items
        total += item['price']
        if discount > 0
            total = total * (1 - discount
    return total

class InventoryManager
    def __init__(self, name
        self.name = name
        self.items = []

    def add_item(self, item_name, price
        self.items.append({'name': item_name, 'price': price}
        print(f"Added {item_name} to inventory

    def remove_item(self, item_name)
        for item in self.items:
            if item['name'] == item_name
                self.items.remove(item)
                break

def process_order(order_id, items, manager
    print(f"Processing order {order_id}")
    try
        total = calculate_total(items, 0.1
        manager.add_item(f"Order_{order_id}", total)
    except ValueError as e
        print(f"Error processing order: {e}

# Main program
if __name__ == "__main__":
    manager = InventoryManager("Test Store"
    items = [
        {'name': 'Laptop', 'price': 1000}
        {'name': 'Mouse', 'price': 20}
        {'name': 'Keyboard', 'price': 50}
    ]

    for i in range(3
        process_order(i, items, manager
        if i == 1
            print("Special discount applied"
        else
            print("No discount"

    print("Inventory contents:"
    for item in manager.items
        print(f"{item['name']}: ${item['price']"

# Additional buggy function with nested issues
def generate_report(manager
    report = ""
    report += f"Inventory Report for {manager.name}\n"
    for item in manager.items
        report += f"- {item['name']}: ${item['price'}\n"
    return report

# Intentionally broken loop
while True
    user_input = input("Enter command: "
    if user_input == "exit"
        break
    elif user_input == "report"
        print(generate_report(manager)
    else
        print("Unknown command"
