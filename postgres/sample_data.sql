-- Fictional demonstration records only. No company or customer data is used.

INSERT INTO branches (branch_id, branch_name, city) VALUES
    (1, 'North Hub', 'Bengaluru'),
    (2, 'Central Hub', 'Hyderabad'),
    (3, 'South Hub', 'Chennai')
ON CONFLICT (branch_id) DO NOTHING;

INSERT INTO customers (customer_id, customer_name, city, customer_segment, created_at, is_active) VALUES
    (1, 'Cedar Pantry', 'Bengaluru', 'Retail', '2024-09-12', TRUE),
    (2, 'Maple Mart', 'Hyderabad', 'Wholesale', '2024-10-03', TRUE),
    (3, 'Daylight Grocer', 'Chennai', 'Retail', '2024-10-20', TRUE),
    (4, 'Green Basket', 'Mysuru', 'Retail', '2024-11-08', TRUE),
    (5, 'Riverbend Store', 'Kochi', 'Wholesale', '2024-11-21', FALSE),
    (6, 'Market Lane', 'Pune', 'Retail', '2024-12-02', TRUE),
    (7, 'Juniper Foods', 'Hyderabad', 'Wholesale', '2024-12-15', TRUE),
    (8, 'Cornerstone Shop', 'Chennai', 'Retail', '2024-12-29', TRUE)
ON CONFLICT (customer_id) DO NOTHING;

INSERT INTO products (product_id, product_name, category, list_price, is_active) VALUES
    (1, 'Tea', 'Beverages', 120.00, TRUE),
    (2, 'Coffee', 'Beverages', 40.00, TRUE),
    (3, 'Soap', 'Household', 80.00, TRUE),
    (4, 'Cooking oil', 'Grocery', 60.00, TRUE),
    (5, 'Spice mix', 'Grocery', 25.00, TRUE)
ON CONFLICT (product_id) DO NOTHING;

INSERT INTO orders (order_id, customer_id, branch_id, order_date, status, promised_delivery_date, delivered_at) VALUES
    (1001, 1, 1, '2025-01-03', 'delivered',  '2025-01-06', '2025-01-05'),
    (1002, 2, 1, '2025-01-10', 'delivered',  '2025-01-15', '2025-01-16'),
    (1003, 3, 2, '2025-01-12', 'processing', '2025-01-20', NULL),
    (1004, 1, 2, '2025-01-20', 'delivered',  '2025-01-25', '2025-01-24'),
    (1005, 4, 3, '2025-02-02', 'delivered',  '2025-02-06', '2025-02-06'),
    (1006, 5, 1, '2025-02-10', 'cancelled',  '2025-02-17', NULL),
    (1007, 6, 2, '2025-02-14', 'delivered',  '2025-02-18', '2025-02-21'),
    (1008, 2, 3, '2025-02-20', 'delivered',  '2025-02-26', '2025-02-25'),
    (1009, 3, 1, '2025-03-03', 'delivered',  '2025-03-08', '2025-03-08'),
    (1010, 7, 2, '2025-03-07', 'processing', '2025-03-15', NULL),
    (1011, 1, 1, '2025-03-12', 'delivered',  '2025-03-18', '2025-03-17'),
    (1012, 8, 3, '2025-03-15', 'delivered',  '2025-03-20', '2025-03-22')
ON CONFLICT (order_id) DO NOTHING;

INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price) VALUES
    (1,  1001, 1,  4, 120.00),
    (2,  1001, 3,  2,  80.00),
    (3,  1002, 1,  2, 120.00),
    (4,  1002, 2,  5,  40.00),
    (5,  1003, 4,  3,  60.00),
    (6,  1004, 2, 10,  40.00),
    (7,  1004, 5,  2,  25.00),
    (8,  1005, 4,  8,  60.00),
    (9,  1006, 3,  6,  80.00),
    (10, 1007, 1,  3, 120.00),
    (11, 1007, 5,  4,  25.00),
    (12, 1008, 3,  4,  80.00),
    (13, 1008, 4,  2,  60.00),
    (14, 1009, 2, 12,  40.00),
    (15, 1010, 5,  7,  25.00),
    (16, 1011, 1,  5, 120.00),
    (17, 1012, 3,  2,  80.00),
    (18, 1012, 5,  3,  25.00)
ON CONFLICT (order_item_id) DO NOTHING;

