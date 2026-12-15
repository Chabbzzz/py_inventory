-- Phone Store & Inventory Management System
-- Run in phpMyAdmin or the MariaDB client. Test users (all use password `password`):
-- admin@phonestore.local | customer1@example.com | customer2@example.com
-- The bcrypt value below is a valid bcrypt hash for `password`.

CREATE DATABASE IF NOT EXISTS phone_store_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE phone_store_db;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS cart_items;
DROP TABLE IF EXISTS favorites;
DROP TABLE IF EXISTS phones;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE users (
  id INT NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(120) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('shop','customer') NOT NULL DEFAULT 'customer',
  store_name VARCHAR(100) NOT NULL DEFAULT '',
  phone VARCHAR(20) NOT NULL DEFAULT '',
  address TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  KEY ix_users_email (email),
  KEY ix_users_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE phones (
  id INT NOT NULL AUTO_INCREMENT,
  shop_id INT NOT NULL,
  brand VARCHAR(50) NOT NULL,
  model VARCHAR(100) NOT NULL,
  specs VARCHAR(100) NOT NULL,
  `condition` ENUM('Brand New','Pre-owned') NOT NULL DEFAULT 'Brand New',
  price DECIMAL(10,2) NOT NULL,
  stock INT NOT NULL DEFAULT 0,
  description TEXT NOT NULL,
  image_url VARCHAR(255) NOT NULL DEFAULT '',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY ix_phones_brand (brand),
  KEY ix_phones_model (model),
  KEY ix_phones_active_stock (is_active, stock),
  KEY ix_phones_shop_id (shop_id),
  CONSTRAINT fk_phones_shop FOREIGN KEY (shop_id) REFERENCES users(id) ON DELETE RESTRICT,
  CONSTRAINT chk_phones_price CHECK (price >= 0),
  CONSTRAINT chk_phones_stock CHECK (stock >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE favorites (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  phone_id INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_favorites_user_phone (user_id, phone_id),
  KEY ix_favorites_phone (phone_id),
  CONSTRAINT fk_favorites_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_favorites_phone FOREIGN KEY (phone_id) REFERENCES phones(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE cart_items (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  phone_id INT NOT NULL,
  quantity INT NOT NULL DEFAULT 1,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_cart_user_phone (user_id, phone_id),
  KEY ix_cart_phone (phone_id),
  CONSTRAINT chk_cart_quantity CHECK (quantity >= 1),
  CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_cart_phone FOREIGN KEY (phone_id) REFERENCES phones(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE orders (
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  shop_id INT NOT NULL,
  order_number VARCHAR(30) NOT NULL,
  total_amount DECIMAL(10,2) NOT NULL,
  recipient_name VARCHAR(100) NOT NULL,
  contact_number VARCHAR(20) NOT NULL,
  shipping_address TEXT NOT NULL,
  payment_method VARCHAR(50) NOT NULL,
  payment_ref VARCHAR(100) NULL,
  status ENUM('Pending','Confirmed','Shipped','Completed','Cancelled') NOT NULL DEFAULT 'Pending',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_orders_order_number (order_number),
  KEY ix_orders_user_created (user_id, created_at),
  KEY ix_orders_shop_id (shop_id),
  KEY ix_orders_status_created (status, created_at),
  CONSTRAINT chk_orders_total CHECK (total_amount >= 0),
  CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
  CONSTRAINT fk_orders_shop FOREIGN KEY (shop_id) REFERENCES users(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE order_items (
  id INT NOT NULL AUTO_INCREMENT,
  order_id INT NOT NULL,
  phone_id INT NOT NULL,
  quantity INT NOT NULL,
  unit_price DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (id),
  KEY ix_order_items_order (order_id),
  KEY ix_order_items_phone (phone_id),
  CONSTRAINT chk_order_items_quantity CHECK (quantity >= 1),
  CONSTRAINT chk_order_items_unit_price CHECK (unit_price >= 0),
  CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  CONSTRAINT fk_order_items_phone FOREIGN KEY (phone_id) REFERENCES phones(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO users (full_name,email,password_hash,role,store_name,phone,address) VALUES
('Store Administrator','admin@phonestore.local','$2b$12$Klj.yII6VuN8coWkfOE6e.dCihX7jGkBFYe/WDCztYw80Pc/OeCXG','shop','Nova Mobile','09170000001','Phone Store HQ'),
('Alex Customer','customer1@example.com','$2b$12$Klj.yII6VuN8coWkfOE6e.dCihX7jGkBFYe/WDCztYw80Pc/OeCXG','customer','','09171234567','Makati City'),
('Jamie Customer','customer2@example.com','$2b$12$Klj.yII6VuN8coWkfOE6e.dCihX7jGkBFYe/WDCztYw80Pc/OeCXG','customer','','09179876543','Quezon City');

INSERT INTO phones (shop_id,brand,model,specs,`condition`,price,stock,description,image_url,is_active) VALUES
(1,'Apple','iPhone 15','6GB RAM / 128GB','Brand New',44990.00,8,'Dynamic Island, A16 Bionic, 48MP camera.','https://images.unsplash.com/photo-1695048133142-1a20484d2569?w=800',TRUE),
(1,'Apple','iPhone 13','4GB RAM / 128GB','Pre-owned',22990.00,3,'Excellent condition, battery health checked.','https://images.unsplash.com/photo-1632633173522-7e1a72c4e9b0?w=800',TRUE),
(1,'Samsung','Galaxy S24','8GB RAM / 256GB','Brand New',45990.00,6,'Galaxy AI, bright AMOLED display, triple camera.','https://images.unsplash.com/photo-1610945265064-0e34e5519bbf?w=800',TRUE),
(1,'Samsung','Galaxy A55','8GB RAM / 256GB','Brand New',23990.00,12,'Large Super AMOLED screen and all-day battery.','https://images.unsplash.com/photo-1598327105666-5b89351aff97?w=800',TRUE),
(1,'Xiaomi','Redmi Note 13 Pro','8GB RAM / 256GB','Brand New',15990.00,0,'200MP camera and 120Hz AMOLED display.','https://images.unsplash.com/photo-1598327105666-5b89351aff97?w=800',TRUE),
(1,'Google','Pixel 8','8GB RAM / 128GB','Pre-owned',27990.00,2,'Clean Android experience with computational photography.','https://images.unsplash.com/photo-1598327105666-5b89351aff97?w=800',TRUE),
(1,'OnePlus','Nord 3','16GB RAM / 256GB','Brand New',21990.00,5,'Fast performance and 80W fast charging.','https://images.unsplash.com/photo-1598327105666-5b89351aff97?w=800',TRUE),
(1,'OPPO','Reno 11','8GB RAM / 256GB','Brand New',18990.00,1,'Portrait camera system with fast charging.','https://images.unsplash.com/photo-1598327105666-5b89351aff97?w=800',TRUE);
