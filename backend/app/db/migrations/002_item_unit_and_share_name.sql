-- 002_item_unit_and_share_name.sql: Add item.unit and sharing.custom_name

ALTER TABLE item ADD COLUMN unit VARCHAR(10) NOT NULL DEFAULT 'count'
    CHECK (unit IN ('count', 'kg', 'g', 'ml', 'l'));

ALTER TABLE sharing ADD COLUMN custom_name VARCHAR(100) NULL;
