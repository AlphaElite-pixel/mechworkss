import pytest
from mechworks.db import init_db,execute,query
from mechworks.auth import hash_password, create_user, authenticate

@pytest.fixture(autouse=True)
def isolated_db(tmp_path,monkeypatch):
    import mechworks.db as db
    monkeypatch.setattr(db,"DATA_DIR",tmp_path)
    monkeypatch.setattr(db,"DB_PATH",tmp_path/"test.sqlite3")
    db.init_db()

def test_equipment_crud():
    execute("INSERT INTO equipment(name,status,created_at) VALUES(?,?,?)",("Lathe","Operational","now"))
    assert query("SELECT name FROM equipment")[0]["name"]=="Lathe"

def test_unique_asset_tag():
    execute("INSERT INTO equipment(name,asset_tag,status,created_at) VALUES(?,?,?,?)",("Lathe","A1","Operational","now"))
    with pytest.raises(Exception):
        execute("INSERT INTO equipment(name,asset_tag,status,created_at) VALUES(?,?,?,?)",("Mill","A1","Operational","now"))

def test_foreign_key_maintenance():
    with pytest.raises(Exception):
        execute("INSERT INTO maintenance(equipment_id,task,due_date) VALUES(?,?,?)",(999,"Oil","2026-12-20"))

def test_stock_constraint():
    execute("INSERT INTO parts(name,quantity) VALUES(?,?)",("Bearing",1))
    with pytest.raises(Exception): execute("UPDATE parts SET quantity=-1")

def test_stock_movement():
    pid=execute("INSERT INTO parts(name,quantity) VALUES(?,?)",("Belt",4))
    execute("INSERT INTO stock_movements(part_id,delta,note,movement_date) VALUES(?,?,?,?)",(pid,-1,"used","2026-12-12"))
    assert query("SELECT delta FROM stock_movements")[0]["delta"]==-1

def test_password_minimum_length():
    with pytest.raises(ValueError): hash_password("short")

def test_user_authentication():
    create_user("operator1","a-secure-password-123","technician")
    assert authenticate("operator1","a-secure-password-123")["role"]=="technician"
    assert authenticate("operator1","wrong-password") is None

def test_sqlite_backup_restore(tmp_path,monkeypatch):
    import mechworks.db as db
    monkeypatch.setattr(db,"DATA_DIR",tmp_path)
    monkeypatch.setattr(db,"DB_PATH",tmp_path/"test.sqlite3")
    db.init_db()
    execute("INSERT INTO equipment(name,status,created_at) VALUES(?,?,?)",("Pump","Operational","now"))
    data=db.backup_bytes().getvalue()
    execute("DELETE FROM equipment")
    db.restore_db(data)
    assert query("SELECT name FROM equipment")[0]["name"]=="Pump"
