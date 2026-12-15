-- Run this once on an EXISTING phone_store_db. It preserves users, listings, and receipts.
-- Do not run schema.sql on an existing database: schema.sql drops and recreates the tables.
USE phone_store_db;

ALTER TABLE users ADD COLUMN store_name VARCHAR(100) NOT NULL DEFAULT '' AFTER role;
UPDATE users SET store_name = CASE
  WHEN email = 'admin@phonestore.local' THEN 'Nova Mobile'
  ELSE CONCAT(full_name, ' Store')
END WHERE role = 'shop';

-- Existing shared listings and their historical orders belong to the original shop.
ALTER TABLE phones ADD COLUMN shop_id INT NULL AFTER id;
UPDATE phones SET shop_id = (SELECT id FROM users WHERE email = 'admin@phonestore.local' AND role = 'shop' LIMIT 1);
ALTER TABLE phones MODIFY COLUMN shop_id INT NOT NULL;
ALTER TABLE phones ADD INDEX ix_phones_shop_id (shop_id);
ALTER TABLE phones ADD CONSTRAINT fk_phones_shop FOREIGN KEY (shop_id) REFERENCES users(id) ON DELETE RESTRICT;

ALTER TABLE orders ADD COLUMN shop_id INT NULL AFTER user_id;
UPDATE orders SET shop_id = (SELECT id FROM users WHERE email = 'admin@phonestore.local' AND role = 'shop' LIMIT 1);
ALTER TABLE orders MODIFY COLUMN shop_id INT NOT NULL;
ALTER TABLE orders ADD INDEX ix_orders_shop_id (shop_id);
ALTER TABLE orders ADD CONSTRAINT fk_orders_shop FOREIGN KEY (shop_id) REFERENCES users(id) ON DELETE RESTRICT;
