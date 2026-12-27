CREATE DATABASE IF NOT EXISTS smartroute
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smartroute;

CREATE TABLE IF NOT EXISTS users (
  user_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(254) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('admin', 'analyst', 'operator', 'user') NOT NULL DEFAULT 'user',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_role_active (role, is_active)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS customers (
  customer_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(254) NULL,
  phone VARCHAR(32) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (customer_id),
  UNIQUE KEY uq_customers_email (email),
  KEY idx_customers_name (full_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS drivers (
  driver_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  driver_code VARCHAR(40) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  phone VARCHAR(32) NULL,
  license_number VARCHAR(80) NULL,
  employment_status ENUM('active', 'inactive', 'on_leave') NOT NULL DEFAULT 'active',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (driver_id),
  UNIQUE KEY uq_drivers_code (driver_code),
  UNIQUE KEY uq_drivers_license (license_number),
  KEY idx_drivers_status (employment_status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS warehouses (
  warehouse_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  warehouse_code VARCHAR(40) NOT NULL,
  warehouse_name VARCHAR(120) NOT NULL,
  city VARCHAR(100) NOT NULL,
  address VARCHAR(255) NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (warehouse_id),
  UNIQUE KEY uq_warehouses_code (warehouse_code),
  KEY idx_warehouses_city (city),
  KEY idx_warehouses_active (is_active)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS routes (
  route_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  route_code VARCHAR(60) NOT NULL,
  route_name VARCHAR(160) NOT NULL,
  origin VARCHAR(100) NOT NULL,
  destination VARCHAR(100) NOT NULL,
  distance_km DECIMAL(10, 2) NOT NULL,
  estimated_duration_hours DECIMAL(8, 2) NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (route_id),
  UNIQUE KEY uq_routes_code (route_code),
  KEY idx_routes_origin_destination (origin, destination),
  KEY idx_routes_active (is_active)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS shipments (
  shipment_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  shipment_code VARCHAR(50) NOT NULL,
  customer_id BIGINT UNSIGNED NOT NULL,
  route_id BIGINT UNSIGNED NOT NULL,
  driver_id BIGINT UNSIGNED NULL,
  warehouse_id BIGINT UNSIGNED NULL,
  order_date DATE NOT NULL,
  dispatch_date DATE NULL,
  expected_delivery_date DATE NOT NULL,
  actual_delivery_date DATE NULL,
  distance_km DECIMAL(10, 2) NOT NULL,
  traffic_condition ENUM('low', 'moderate', 'heavy', 'severe', 'unknown')
    NOT NULL DEFAULT 'unknown',
  weather_condition ENUM('clear', 'rain', 'storm', 'fog', 'snow', 'unknown')
    NOT NULL DEFAULT 'unknown',
  warehouse_processing_hours DECIMAL(8, 2) NOT NULL DEFAULT 0,
  transportation_cost DECIMAL(12, 2) NOT NULL DEFAULT 0,
  delivery_status ENUM('pending', 'in_transit', 'delivered', 'delayed', 'cancelled')
    NOT NULL DEFAULT 'pending',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (shipment_id),
  UNIQUE KEY uq_shipments_code (shipment_code),
  KEY idx_shipments_status_expected_date (delivery_status, expected_delivery_date),
  KEY idx_shipments_order_date (order_date),
  KEY idx_shipments_route_status (route_id, delivery_status),
  KEY idx_shipments_customer (customer_id),
  KEY idx_shipments_driver (driver_id),
  KEY idx_shipments_warehouse (warehouse_id),
  CONSTRAINT fk_shipments_customer
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_shipments_route
    FOREIGN KEY (route_id) REFERENCES routes (route_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_shipments_driver
    FOREIGN KEY (driver_id) REFERENCES drivers (driver_id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_shipments_warehouse
    FOREIGN KEY (warehouse_id) REFERENCES warehouses (warehouse_id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
  notification_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id BIGINT UNSIGNED NULL,
  shipment_id BIGINT UNSIGNED NULL,
  notification_type ENUM(
    'high_risk',
    'delayed_shipment',
    'status_update',
    'pattern_alert',
    'bottleneck'
  ) NOT NULL,
  title VARCHAR(160) NOT NULL,
  message TEXT NOT NULL,
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (notification_id),
  KEY idx_notifications_user_read_created (user_id, is_read, created_at),
  KEY idx_notifications_shipment (shipment_id),
  CONSTRAINT fk_notifications_user
    FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  CONSTRAINT fk_notifications_shipment
    FOREIGN KEY (shipment_id) REFERENCES shipments (shipment_id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS customer_feedback (
  feedback_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  customer_id BIGINT UNSIGNED NOT NULL,
  shipment_id BIGINT UNSIGNED NOT NULL,
  rating TINYINT UNSIGNED NOT NULL,
  feedback_text TEXT NULL,
  submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (feedback_id),
  KEY idx_feedback_customer_submitted (customer_id, submitted_at),
  KEY idx_feedback_shipment (shipment_id),
  KEY idx_feedback_rating (rating),
  CONSTRAINT fk_feedback_customer
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_feedback_shipment
    FOREIGN KEY (shipment_id) REFERENCES shipments (shipment_id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT chk_feedback_rating CHECK (rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS complaints (
  complaint_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  customer_id BIGINT UNSIGNED NOT NULL,
  shipment_id BIGINT UNSIGNED NULL,
  subject VARCHAR(160) NOT NULL,
  description TEXT NOT NULL,
  priority ENUM('low', 'normal', 'high', 'urgent') NOT NULL DEFAULT 'normal',
  status ENUM('open', 'in_progress', 'resolved', 'closed') NOT NULL DEFAULT 'open',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (complaint_id),
  KEY idx_complaints_customer_created (customer_id, created_at),
  KEY idx_complaints_status_priority (status, priority),
  KEY idx_complaints_shipment (shipment_id),
  CONSTRAINT fk_complaints_customer
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_complaints_shipment
    FOREIGN KEY (shipment_id) REFERENCES shipments (shipment_id)
    ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;
