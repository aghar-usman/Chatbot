import os
import logging
import pandas as pd
import psycopg2
from contextlib import contextmanager
from dotenv import load_dotenv
from typing import Optional
from datetime import datetime
import re

# Configure logging (consistent with app1.py)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("sales_bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration constants
MAX_SQL_ATTEMPTS = 3
DB_CONNECTION_TIMEOUT = 20
BATCH_SIZE = 100  # Number of rows to insert per batch

# SQL to create the customers table with BIGINT for customerid, createdby, modifiedby
CREATE_TABLE_SQL = """
-- Creating the customers table in the public schema
CREATE TABLE public.customers (
    customerid BIGINT PRIMARY KEY,
    customercode VARCHAR(50) NOT NULL,
    customername VARCHAR(100) NOT NULL,
    customeraddress TEXT,
    pincode VARCHAR(6),
    contactnumber VARCHAR(15),
    customeremail VARCHAR(100),
    routeid INTEGER,
    branchid INTEGER,
    customertypeid INTEGER,
    gstnumber VARCHAR(15),
    city VARCHAR(100),
    stateid INTEGER,
    countryid INTEGER,
    latitude NUMERIC(10,7),
    longitude NUMERIC(10,7),
    createdby BIGINT,
    createdon TIMESTAMP,
    modifiedby BIGINT,
    modifiedon TIMESTAMP,
    isactive BOOLEAN NOT NULL DEFAULT TRUE,
    isdelete BOOLEAN NOT NULL DEFAULT FALSE
);

-- Adding a comment to describe the table
COMMENT ON TABLE public.customers IS 'Table to store customer information for the Indian sales distribution system';

-- Adding comments to describe each column
COMMENT ON COLUMN public.customers.customerid IS 'Unique identifier for the customer (Primary Key)';
COMMENT ON COLUMN public.customers.customercode IS 'Unique code assigned to the customer';
COMMENT ON COLUMN public.customers.customername IS 'Name of the customer or business';
COMMENT ON COLUMN public.customers.customeraddress IS 'Physical address of the customer';
COMMENT ON COLUMN public.customers.pincode IS 'Indian postal PIN code (6 digits)';
COMMENT ON COLUMN public.customers.contactnumber IS 'Customer contact phone number';
COMMENT ON COLUMN public.customers.customeremail IS 'Customer email address';
COMMENT ON COLUMN public.customers.routeid IS 'Identifier for the delivery route';
COMMENT ON COLUMN public.customers.branchid IS 'Identifier for the branch servicing the customer';
COMMENT ON COLUMN public.customers.customertypeid IS 'Identifier for the customer type';
COMMENT ON COLUMN public.customers.gstnumber IS 'GST Identification Number (15 characters)';
COMMENT ON COLUMN public.customers.city IS 'City where the customer is located';
COMMENT ON COLUMN public.customers.stateid IS 'Identifier for the state';
COMMENT ON COLUMN public.customers.countryid IS 'Identifier for the country';
COMMENT ON COLUMN public.customers.latitude IS 'Geographic latitude of the customer location';
COMMENT ON COLUMN public.customers.longitude IS 'Geographic longitude of the customer location';
COMMENT ON COLUMN public.customers.createdby IS 'User ID who created the record';
COMMENT ON COLUMN public.customers.createdon IS 'Timestamp when the record was created';
COMMENT ON COLUMN public.customers.modifiedby IS 'User ID who last modified the record';
COMMENT ON COLUMN public.customers.modifiedon IS 'Timestamp when the record was last modified';
COMMENT ON COLUMN public.customers.isactive IS 'Indicates if the customer is active';
COMMENT ON COLUMN public.customers.isdelete IS 'Soft delete flag for the customer';
"""

# Database Manager (adapted from app1.py)
class DatabaseManager:
    @staticmethod
    @contextmanager
    def get_connection():
        conn = None
        attempt = 0
        while attempt < MAX_SQL_ATTEMPTS:
            try:
                db_host = os.getenv("DB_HOST")
                db_port = os.getenv("DB_PORT", "5432")
                db_name = os.getenv("DB_NAME")
                db_user = os.getenv("DB_USER")
                db_password = os.getenv("DB_PASSWORD")
                if not all([db_host, db_name, db_user, db_password]):
                    raise ValueError("Missing database credentials")
                conn = psycopg2.connect(
                    host=db_host,
                    port=db_port,
                    dbname=db_name,
                    user=db_user,
                    password=db_password,
                    connect_timeout=DB_CONNECTION_TIMEOUT
                )
                conn.autocommit = False
                logger.info(f"PostgreSQL connection established (attempt {attempt + 1})")
                yield conn
                return
            except psycopg2.Error as e:
                logger.warning(f"Connection attempt {attempt + 1} failed: {e}")
                attempt += 1
                if attempt < MAX_SQL_ATTEMPTS:
                    import time
                    time.sleep(1 + attempt)
            finally:
                if conn and not conn.closed:
                    try:
                        conn.close()
                        logger.info("PostgreSQL connection closed")
                    except Exception as e:
                        logger.error(f"Error closing connection: {e}")
        raise ConnectionError("Failed to connect to PostgreSQL database after maximum attempts")

# Function to parse non-standard timestamp
def parse_timestamp(value: Optional[str]) -> Optional[str]:
    if not value or pd.isna(value):
        return None
    try:
        value = str(value).strip()
        if re.match(r'^\d{1,2}:\d{2}\.\d$', value):
            parts = value.split(':')
            minutes = int(parts[0])
            seconds = float(parts[1])
            current_date = datetime.now().strftime('%Y-%m-%d')
            return f"{current_date} {minutes:02d}:{int(seconds):02d}.{int((seconds % 1) * 10)}"
        elif re.match(r'^\d{1,2}:\d{2}:\d{2}$', value):
            current_date = datetime.now().strftime('%Y-%m-%d')
            return f"{current_date} {value}"
        else:
            logger.warning(f"Invalid timestamp format: {value}")
            return None
    except Exception as e:
        logger.warning(f"Failed to parse timestamp {value}: {e}")
        return None

# Function to validate integer/bigint values
def validate_integer(value, column: str, row_index: int) -> Optional[int]:
    if pd.isna(value) or value is None:
        return None
    try:
        # Convert to float first to handle scientific notation or strings
        val = float(str(value).strip())
        if not val.is_integer():
            logger.warning(f"Row {row_index}: Non-integer value {value} in column {column}")
            return None
        val = int(val)
        return val
    except (ValueError, TypeError, OverflowError) as e:
        logger.warning(f"Row {row_index}: Invalid value {value} in column {column}: {e}")
        return None

# Function to create the customers table
def create_customers_table():
    try:
        with DatabaseManager.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' AND table_name = 'customers'
                    )
                """)
                table_exists = cur.fetchone()[0]
                
                if table_exists:
                    response = input("A 'customers' table already exists. Drop and recreate it? (y/n): ").strip().lower()
                    if response != 'y':
                        logger.info("Aborting table creation")
                        return False
                    cur.execute("DROP TABLE public.customers CASCADE")
                    logger.info("Dropped existing customers table")
                
                cur.execute(CREATE_TABLE_SQL)
                conn.commit()
                logger.info("Created new customers table")
                return True
    except psycopg2.Error as e:
        logger.error(f"Failed to create customers table: {e}")
        raise

# Function to insert CSV data into customers table
def insert_csv_to_customers(csv_file_path: str, table_name: str = "customers"):
    try:
        logger.info(f"Reading CSV file: {csv_file_path}")
        df = pd.read_csv(csv_file_path)
        
        logger.info(f"CSV columns: {list(df.columns)}")
        
        df.columns = [col.lower().strip() for col in df.columns]
        
        # Clean and preprocess data
        df['isactive'] = df['isactive'].apply(lambda x: True if x == 1 else False)
        df['isdelete'] = df['isdelete'].apply(lambda x: False if x == 0 else True)
        
        if 'createdon' in df.columns:
            df['createdon'] = df['createdon'].apply(parse_timestamp)
        if 'modifiedon' in df.columns:
            df['modifiedon'] = df['modifiedon'].apply(parse_timestamp)
        
        # Validate integer/bigint columns
        integer_columns = ['routeid', 'branchid', 'customertypeid', 'stateid', 'countryid']
        bigint_columns = ['customerid', 'createdby', 'modifiedby']
        for col in integer_columns + bigint_columns:
            if col in df.columns:
                df[col] = [validate_integer(val, col, i+1) for i, val in df[col].items()]
        
        df = df.replace('', None).replace('NULL', None)
        
        # Track failed rows
        failed_rows = []
        
        with DatabaseManager.get_connection() as conn:
            table_columns = [
                'customerid', 'customercode', 'customername', 'customeraddress', 'pincode',
                'contactnumber', 'customeremail', 'routeid', 'branchid', 'customertypeid',
                'gstnumber', 'city', 'stateid', 'countryid', 'latitude', 'longitude',
                'createdby', 'createdon', 'modifiedby', 'modifiedon', 'isactive', 'isdelete'
            ]
            
            insert_columns = [col for col in table_columns if col in df.columns]
            if not insert_columns:
                raise ValueError("No matching columns found between CSV and table schema")
            
            logger.info(f"Inserting columns: {insert_columns}")
            
            columns_str = ", ".join(insert_columns)
            placeholders = ", ".join(["%s" for _ in insert_columns])
            insert_query = f"INSERT INTO {table_name} ({columns_str}) VALUES ({placeholders})"
            
            with conn.cursor() as cur:
                total_rows = len(df)
                inserted_rows = 0
                for start in range(0, total_rows, BATCH_SIZE):
                    end = min(start + BATCH_SIZE, total_rows)
                    batch = df.iloc[start:end][insert_columns]
                    
                    records = [tuple(row[col] for col in insert_columns) for _, row in batch.iterrows()]
                    
                    try:
                        cur.executemany(insert_query, records)
                        conn.commit()
                        inserted_rows += len(records)
                        logger.info(f"Inserted {len(records)} rows (batch {start//BATCH_SIZE + 1})")
                    except psycopg2.Error as e:
                        conn.rollback()
                        logger.error(f"Failed to insert batch {start//BATCH_SIZE + 1}: {e}")
                        for idx, (record, row) in enumerate(zip(records, batch.index), start):
                            try:
                                cur.execute(insert_query, record)
                                conn.commit()
                                inserted_rows += 1
                            except psycopg2.Error as e:
                                conn.rollback()
                                row_index = start + idx + 1
                                logger.warning(f"Failed to insert row {row_index}: {e}")
                                logger.debug(f"Row {row_index} data: {df.iloc[row].to_dict()}")
                                failed_rows.append(df.iloc[row].to_dict())
                
                logger.info(f"Total rows inserted: {inserted_rows}/{total_rows}")
                
                # Save failed rows to CSV
                if failed_rows:
                    failed_df = pd.DataFrame(failed_rows)
                    failed_df.to_csv("failed_rows.csv", index=False)
                    logger.info(f"Saved {len(failed_rows)} failed rows to failed_rows.csv")
                
    except Exception as e:
        logger.error(f"Failed to insert CSV data: {e}")
        raise

if __name__ == "__main__":
    CSV_FILE_PATH = "customer_data.csv"  # Update with actual path if different
    try:
        load_dotenv()
        if create_customers_table():
            insert_csv_to_customers(CSV_FILE_PATH)
    except Exception as e:
        logger.error(f"Script execution failed: {e}")