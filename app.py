from flask import Flask, jsonify, request
from flask_jwt_extended import JWTManager, jwt_required, create_access_token
from flask_caching import Cache
import sqlite3

app = Flask(__name__)

# JWT Configuration
app.config['JWT_SECRET_KEY'] = 'your-secret-key'  # Change this in production
jwt = JWTManager(app)

# Caching Configuration
app.config['CACHE_TYPE'] = 'simple'
cache = Cache(app)

def get_db_connection():
    conn = sqlite3.connect('restaurant.db')
    conn.row_factory = sqlite3.Row
    return conn


@app.route('/login', methods=['POST'])
def login():
    """
    Authenticate user and return JWT token.
    Expects JSON: {"username": "admin", "password": "password"}
    """
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    # Simple authentication (replace with real auth in production)
    if username == 'admin' and password == 'password':
        access_token = create_access_token(identity=username)
        return jsonify(access_token=access_token), 200
    else:
        return jsonify({"msg": "Bad username or password"}), 401


@app.route('/orders', methods=['GET'])
@jwt_required()
@cache.cached(timeout=300)  # Cache for 5 minutes
def get_orders():
    """
    Retrieve all orders with full details: items, prices, quantities, sizes, totals, and payment details.
    Optional query parameters: order_id (int) to filter by specific order.
    Requires JWT authentication.
    """
    try:
        order_id_filter = request.args.get('order_id', type=int)

        conn = get_db_connection()
        cursor = conn.cursor()

        # Query to get all orders with item details
        query = '''
            SELECT
                o.id,
                o.order_date,
                o.order_id,
                o.item_id,
                mi.name as item_name,
                mi.size,
                o.price,
                o.qty,
                o.order_status,
                o.total,
                p.payment_date,
                p.payment_id,
                p.amount as payment_amount,
                p.tips,
                p.discount,
                p.total_paid,
                p.payment_type,
                p.payment_status
            FROM orders o
            LEFT JOIN menu_items mi ON o.item_id = mi.id
            LEFT JOIN payments p ON o.order_id = p.order_id
        '''
        params = []
        if order_id_filter:
            query += ' WHERE o.order_id = ?'
            params.append(order_id_filter)
        query += ' ORDER BY o.order_id, o.id'

        cursor.execute(query, params)

        rows = cursor.fetchall()
        conn.close()

        # Group orders by order_id
        orders = {}
        for row in rows:
            order_id = row['order_id']
            if order_id not in orders:
                orders[order_id] = {
                    'order_id': order_id,
                    'order_date': row['order_date'],
                    'order_status': row['order_status'],
                    'items': [],
                    'payments': []
                }

            # Add item details
            item = {
                'item_id': row['item_id'],
                'item_name': row['item_name'],
                'size': row['size'],
                'price': row['price'],
                'qty': row['qty'],
                'total': row['total']
            }
            orders[order_id]['items'].append(item)

            # Add payment details if not already added
            if row['payment_id'] and not any(p['payment_id'] == row['payment_id'] for p in orders[order_id]['payments']):
                payment = {
                    'payment_id': row['payment_id'],
                    'payment_date': row['payment_date'],
                    'amount': row['payment_amount'],
                    'tips': row['tips'],
                    'discount': row['discount'],
                    'total_paid': row['total_paid'],
                    'payment_type': row['payment_type'],
                    'payment_status': row['payment_status']
                }
                orders[order_id]['payments'].append(payment)

        return jsonify(list(orders.values()))
    except Exception as e:
        return jsonify({"error": "Internal server error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
