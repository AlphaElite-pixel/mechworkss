import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, timedelta
from mechworks.db import init_db, query, execute, backup_bytes, restore_db
from mechworks.auth import ensure_admin, authenticate, create_user, hash_password
from mechworks.reports import maintenance_pdf

st.set_page_config(page_title="MechWorks", page_icon="⚙️", layout="wide")
init_db()

if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    st.title("⚙️ MechWorks")
    st.subheader("Sign in")
    ensure_admin()
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        user = authenticate(username, password)
        if user:
            st.session_state.user = user
            st.rerun()
        st.error("Invalid username or password.")
    st.info("First run: set MECHWORKS_ADMIN_PASSWORD in your environment before launching. The default admin username is admin.")
    st.stop()

user = st.session_state.user
st.sidebar.write(f"Signed in: **{user['username']}** ({user['role']})")
if st.sidebar.button("Sign out"):
    st.session_state.user = None
    st.rerun()

pages = ["Dashboard", "Equipment", "Maintenance", "Work Orders", "Inventory", "Technicians", "Reports", "Administration"]
page = st.sidebar.radio("Navigation", pages)
if user["role"] == "viewer" and page not in ("Dashboard", "Reports"):
    st.error("Viewer accounts have read-only access to Dashboard and Reports.")
    st.stop()

def frame(sql, params=()):
    return pd.DataFrame(query(sql, params))

def require_admin():
    if user["role"] != "admin":
        st.error("Administrator permission required.")
        st.stop()

st.title("⚙️ MechWorks")
st.caption("Mechanical Workshop Management System")

if page == "Dashboard":
    st.subheader("Workshop overview")
    cards = [
        ("Equipment", "SELECT COUNT(*) n FROM equipment", ()),
        ("Open work orders", "SELECT COUNT(*) n FROM work_orders WHERE status NOT IN ('Completed','Cancelled')", ()),
        ("Overdue maintenance", "SELECT COUNT(*) n FROM maintenance WHERE due_date < ? AND status != 'Completed'", (date.today().isoformat(),)),
        ("Low-stock parts", "SELECT COUNT(*) n FROM parts WHERE quantity <= reorder_level", ()),
    ]
    cols = st.columns(4)
    for col, (label, sql, params) in zip(cols, cards):
        col.metric(label, query(sql, params)[0]["n"])
    a, b = st.columns(2)
    with a:
        data = frame("SELECT status, COUNT(*) count FROM equipment GROUP BY status")
        st.markdown("#### Equipment status")
        if not data.empty: st.plotly_chart(px.pie(data, names="status", values="count"), use_container_width=True)
        else: st.info("No equipment registered.")
    with b:
        data = frame("SELECT status, COUNT(*) count FROM work_orders GROUP BY status")
        st.markdown("#### Work-order status")
        if not data.empty: st.plotly_chart(px.bar(data, x="status", y="count"), use_container_width=True)
        else: st.info("No work orders recorded.")
    st.markdown("#### Maintenance due in the next 30 days")
    st.dataframe(frame("""SELECT m.id, e.name equipment, m.task, m.due_date, m.status
        FROM maintenance m JOIN equipment e ON e.id=m.equipment_id
        WHERE m.due_date BETWEEN ? AND ? AND m.status!='Completed' ORDER BY m.due_date""",
        (date.today().isoformat(), (date.today()+timedelta(days=30)).isoformat())),
        use_container_width=True, hide_index=True)

elif page == "Equipment":
    st.subheader("Equipment register")
    with st.form("add_equipment"):
        name=st.text_input("Equipment name")
        asset=st.text_input("Asset tag / serial (optional)")
        category=st.text_input("Category")
        location=st.text_input("Location")
        purchase=st.date_input("Purchase date", value=date.today())
        status=st.selectbox("Status", ["Operational","Under maintenance","Out of service"])
        notes=st.text_area("Notes")
        if st.form_submit_button("Register equipment"):
            if not name.strip(): st.error("Equipment name is required.")
            else:
                try:
                    execute("INSERT INTO equipment(name,asset_tag,category,location,purchase_date,status,notes) VALUES(?,?,?,?,?,?,?)",
                            (name.strip(), asset.strip() or None, category.strip(), location.strip(), purchase.isoformat(), status, notes.strip()))
                    st.success("Equipment registered.")
                except Exception as exc: st.error(f"Could not save equipment: {exc}")
    data=frame("SELECT * FROM equipment ORDER BY id DESC")
    st.dataframe(data, use_container_width=True, hide_index=True)
    if not data.empty:
        eid=st.selectbox("Equipment record",data.id.tolist())
        new_status=st.selectbox("Update status",["Operational","Under maintenance","Out of service"])
        if st.button("Save equipment status"):
            execute("UPDATE equipment SET status=? WHERE id=?",(new_status,int(eid)))
            st.rerun()

elif page == "Maintenance":
    st.subheader("Maintenance planning")
    equipment=frame("SELECT id,name FROM equipment ORDER BY name")
    if equipment.empty:
        st.info("Register equipment before scheduling maintenance.")
    else:
        with st.form("add_maintenance"):
            eid=st.selectbox("Equipment",equipment.id.tolist(),format_func=lambda x: equipment.loc[equipment.id==x,"name"].iloc[0])
            task=st.text_input("Maintenance task")
            due=st.date_input("Due date",value=date.today()+timedelta(days=7))
            interval=st.number_input("Repeat interval in days (0 = one-time)",min_value=0,value=0)
            if st.form_submit_button("Schedule maintenance"):
                if not task.strip(): st.error("Task is required.")
                else:
                    execute("INSERT INTO maintenance(equipment_id,task,due_date,interval_days,status) VALUES(?,?,?,?,?)",
                            (int(eid),task.strip(),due.isoformat(),int(interval),"Scheduled"))
                    st.success("Maintenance scheduled.")
    data=frame("SELECT m.id,e.name equipment,m.task,m.due_date,m.interval_days,m.status FROM maintenance m JOIN equipment e ON e.id=m.equipment_id ORDER BY m.due_date")
    st.dataframe(data,use_container_width=True,hide_index=True)
    if not data.empty:
        mid=st.selectbox("Maintenance record to complete",data.id.tolist())
        if st.button("Mark completed"):
            row=query("SELECT * FROM maintenance WHERE id=?",(int(mid),))[0]
            execute("UPDATE maintenance SET status='Completed' WHERE id=?",(int(mid),))
            if row["interval_days"]>0:
                next_due=date.fromisoformat(row["due_date"])+timedelta(days=row["interval_days"])
                execute("INSERT INTO maintenance(equipment_id,task,due_date,interval_days,status) VALUES(?,?,?,?,?)",
                        (row["equipment_id"],row["task"],next_due.isoformat(),row["interval_days"],"Scheduled"))
            st.rerun()

elif page == "Work Orders":
    st.subheader("Repair and work orders")
    equipment=frame("SELECT id,name FROM equipment")
    techs=frame("SELECT id,name FROM technicians")
    with st.form("new_work_order"):
        eq_options=[None]+equipment.id.tolist()
        eq=st.selectbox("Equipment",eq_options,format_func=lambda x:"Unassigned" if x is None else equipment.loc[equipment.id==x,"name"].iloc[0])
        title=st.text_input("Job title")
        desc=st.text_area("Fault / work description")
        tech_options=[None]+techs.id.tolist()
        tech=st.selectbox("Technician",tech_options,format_func=lambda x:"Unassigned" if x is None else techs.loc[techs.id==x,"name"].iloc[0])
        priority=st.selectbox("Priority",["Low","Medium","High","Critical"])
        status=st.selectbox("Status",["Open","In progress","On hold","Completed","Cancelled"])
        cost=st.number_input("Cost",min_value=0.0,step=100.0)
        if st.form_submit_button("Create work order"):
            if not title.strip(): st.error("Title is required.")
            else:
                execute("INSERT INTO work_orders(equipment_id,title,description,technician_id,priority,status,cost,created_at) VALUES(?,?,?,?,?,?,?,?)",
                        (eq,title.strip(),desc.strip(),tech,priority,status,float(cost),date.today().isoformat()))
                st.success("Work order created.")
    data=frame("""SELECT w.id,w.title,e.name equipment,t.name technician,w.priority,w.status,w.cost,w.created_at
        FROM work_orders w LEFT JOIN equipment e ON e.id=w.equipment_id
        LEFT JOIN technicians t ON t.id=w.technician_id ORDER BY w.id DESC""")
    st.dataframe(data,use_container_width=True,hide_index=True)
    if not data.empty:
        wid=st.selectbox("Work order",data.id.tolist())
        status2=st.selectbox("New status",["Open","In progress","On hold","Completed","Cancelled"])
        if st.button("Update work order"):
            execute("UPDATE work_orders SET status=? WHERE id=?",(status2,int(wid)))
            st.rerun()

elif page == "Inventory":
    st.subheader("Spare-parts inventory")
    with st.form("new_part"):
        name=st.text_input("Part name")
        sku=st.text_input("SKU")
        qty=st.number_input("Opening quantity",min_value=0,step=1)
        reorder=st.number_input("Reorder level",min_value=0,step=1)
        cost=st.number_input("Unit cost",min_value=0.0,step=100.0)
        if st.form_submit_button("Add part"):
            if not name.strip(): st.error("Part name is required.")
            else:
                try: execute("INSERT INTO parts(name,sku,quantity,reorder_level,unit_cost) VALUES(?,?,?,?,?)",(name.strip(),sku.strip() or None,int(qty),int(reorder),float(cost)))
                except Exception as exc: st.error(f"Could not add part: {exc}")
    data=frame("SELECT * FROM parts ORDER BY name")
    st.dataframe(data,use_container_width=True,hide_index=True)
    if not data.empty:
        st.warning(f"{int((data.quantity <= data.reorder_level).sum())} part(s) at or below reorder level.")
        pid=st.selectbox("Part",data.id.tolist(),format_func=lambda x:data.loc[data.id==x,"name"].iloc[0])
        direction=st.radio("Movement",["Stock in","Stock out"],horizontal=True)
        amount=st.number_input("Quantity to move",min_value=1,step=1)
        note=st.text_input("Movement note")
        if st.button("Record movement"):
            current=query("SELECT quantity FROM parts WHERE id=?",(int(pid),))[0]["quantity"]
            delta=int(amount) if direction=="Stock in" else -int(amount)
            if current+delta<0: st.error("Insufficient stock.")
            else:
                execute("UPDATE parts SET quantity=quantity+? WHERE id=?",(delta,int(pid)))
                execute("INSERT INTO stock_movements(part_id,delta,note,movement_date) VALUES(?,?,?,?)",(int(pid),delta,note.strip(),date.today().isoformat()))
                st.rerun()
        st.dataframe(frame("""SELECT s.id,p.name part,s.delta,s.note,s.movement_date
            FROM stock_movements s JOIN parts p ON p.id=s.part_id ORDER BY s.id DESC"""),
            use_container_width=True,hide_index=True)

elif page == "Technicians":
    st.subheader("Technician directory")
    with st.form("new_technician"):
        name=st.text_input("Name")
        specialty=st.text_input("Specialty")
        phone=st.text_input("Phone")
        email=st.text_input("Email")
        if st.form_submit_button("Add technician"):
            if not name.strip(): st.error("Name is required.")
            else:
                execute("INSERT INTO technicians(name,specialty,phone,email) VALUES(?,?,?,?)",(name.strip(),specialty.strip(),phone.strip(),email.strip()))
                st.success("Technician added.")
    st.dataframe(frame("SELECT id,name,specialty,phone,email FROM technicians ORDER BY name"),use_container_width=True,hide_index=True)

elif page == "Reports":
    st.subheader("Reports and exports")
    equipment=frame("SELECT * FROM equipment")
    maintenance=frame("SELECT m.*,e.name equipment FROM maintenance m JOIN equipment e ON e.id=m.equipment_id")
    work=frame("SELECT * FROM work_orders")
    parts=frame("SELECT * FROM parts")
    st.metric("Total work-order cost",f"{work.cost.sum() if not work.empty else 0:,.2f}")
    for label,data,filename in [("Equipment",equipment,"equipment.csv"),("Maintenance",maintenance,"maintenance.csv"),("Work orders",work,"work_orders.csv"),("Inventory",parts,"inventory.csv")]:
        st.download_button(f"Download {label} CSV",data.to_csv(index=False).encode("utf-8"),filename,"text/csv")
    st.download_button("Download maintenance PDF",maintenance_pdf(maintenance).getvalue(),"maintenance_report.pdf","application/pdf")

elif page == "Administration":
    require_admin()
    st.subheader("Administration")
    st.markdown("#### Create user")
    with st.form("create_user"):
        username=st.text_input("New username")
        password=st.text_input("Temporary password",type="password")
        role=st.selectbox("Role",["viewer","technician","admin"])
        if st.form_submit_button("Create account"):
            try:
                create_user(username,password,role)
                st.success("User created. Share credentials securely and require a password change outside this demo.")
            except Exception as exc: st.error(str(exc))
    st.markdown("#### Database backup and restore")
    st.download_button("Download database backup",backup_bytes(),"mechworks_backup.sqlite","application/octet-stream")
    uploaded=st.file_uploader("Restore trusted SQLite backup",type=["sqlite","db"])
    if uploaded and st.button("Restore database",type="primary"):
        try:
            restore_db(uploaded.getvalue())
            st.success("Database restored. Sign in again.")
            st.session_state.user=None
            st.rerun()
        except Exception as exc: st.error(f"Restore failed: {exc}")
    st.warning("Restoration replaces the current database. Download a backup first.")
