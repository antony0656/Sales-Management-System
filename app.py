import streamlit as st
import psycopg2
import pandas as pd
from datetime import date
from dateutil.relativedelta import relativedelta

def get_connection():
    return psycopg2.connect(
        host="localhost",
        database="Mini Project 1",
        user="postgres",
        password="gdod68dk"
    )

def login(username, password):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
    user = cur.fetchone()
    conn.close()
    return user

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "page" not in st.session_state:
    st.session_state.page = "Dashboard & Reports"

st.title("📊 Sales Management System")

if not st.session_state.logged_in:
    st.subheader("Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        user = login(username, password)
        if user:
            st.session_state.logged_in = True
            st.session_state.user = user
            st.rerun()
        else:
            st.error("Invalid username or password")

else:
    user = st.session_state.user
    role = user[4]
    branch_id = user[3]

    with st.sidebar:
        st.markdown("### Navigation")
        st.markdown("**Go to**")
        if st.button("🔴 📊 Dashboard & Reports"):
            st.session_state.page = "Dashboard & Reports"
            st.rerun()
        if st.button("➕ 📋 Data Entry Workspace"):
            st.session_state.page = "Data Entry Workspace"
            st.rerun()
        if st.button("🟦 ⚙️ Advanced SQL Engine"):
            st.session_state.page = "Advanced SQL Engine"
            st.rerun()
        st.markdown("---")
        st.markdown(f"👤 **User:** {user[1]}")
        st.markdown(f"🔑 **Role:** {role}")
        if st.button("Log Out"):
            st.session_state.logged_in = False
            st.rerun()

    page = st.session_state.page

    # ── DASHBOARD & REPORTS ───────────────────────────────────────────────────
    if page == "Dashboard & Reports":
        conn = get_connection()

        st.subheader("🔍 Filter Controls")
        col1, col2, col3, col4 = st.columns(4)

        if role == "Super Admin":
            branches_df = pd.read_sql("SELECT branch_id, branch_name FROM branches ORDER BY branch_name", conn)
            branch_map = {"All": None} | dict(zip(branches_df["branch_name"], branches_df["branch_id"]))
            with col1:
                sel_branch_name = st.selectbox("Branch Name", list(branch_map.keys()))
                sel_branch_id = branch_map[sel_branch_name]
        else:
            branch_row = pd.read_sql("SELECT branch_name FROM branches WHERE branch_id=%s", conn, params=[branch_id])
            branch_name = branch_row["branch_name"][0]
            with col1:
                st.selectbox("Branch Name", [branch_name])
                sel_branch_id = branch_id

        products_df = pd.read_sql(
            "SELECT DISTINCT product_name FROM customer_sales WHERE product_name IS NOT NULL ORDER BY product_name", conn
        )
        with col2:
            product_list = ["All"] + products_df["product_name"].tolist()
            sel_product = st.selectbox("Product Name", product_list)
        with col3:
            start_date = st.date_input("Start Date", value=pd.to_datetime("2024-01-01"))
        with col4:
            end_date = st.date_input("End Date", value=date.today() + relativedelta(months=6))

        conditions = ["cs.date >= %s", "cs.date <= %s"]
        params = [start_date, end_date]
        if sel_branch_id:
            conditions.append("cs.branch_id = %s")
            params.append(sel_branch_id)
        if sel_product != "All":
            conditions.append("cs.product_name = %s")
            params.append(sel_product)
        where = "WHERE " + " AND ".join(conditions)

        summary = pd.read_sql(f"""
            SELECT
                COALESCE(SUM(cs.gross_sales), 0) AS total_gross,
                COALESCE(SUM(cs.received_amount), 0) AS total_received,
                COALESCE(SUM(cs.pending_amount), 0) AS total_pending
            FROM customer_sales cs {where}
        """, conn, params=params)

        total_gross    = float(summary["total_gross"][0])
        total_received = float(summary["total_received"][0])
        total_pending  = float(summary["total_pending"][0])
        pending_pct    = (total_pending / total_gross * 100) if total_gross > 0 else 0

        st.subheader("💰 Financial Summary")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Overall Revenue (Gross)", f"₹{total_gross:,.2f}")
        k2.metric("Total Received Amount",   f"₹{total_received:,.2f}")
        k3.metric("Total Pending Amount",    f"₹{total_pending:,.2f}")
        k4.metric("Pending Collection Pct",  f"{pending_pct:.1f}%")

        st.subheader("📋 Branch Course Records Summary")
        df = pd.read_sql(f"""
            SELECT cs.sale_id, b.branch_name, cs.name AS student_name,
                   cs.mobile_number, cs.product_name, cs.date AS joining_date,
                   cs.gross_sales, cs.received_amount, cs.pending_amount, cs.status
            FROM customer_sales cs
            JOIN branches b ON cs.branch_id = b.branch_id
            {where}
            ORDER BY cs.date DESC
        """, conn, params=params)
        st.dataframe(df, use_container_width=True)
        conn.close()

    # ── DATA ENTRY WORKSPACE ──────────────────────────────────────────────────
    elif page == "Data Entry Workspace":
        conn = get_connection()
        st.header("📋 Operations Record Creator")
        tab1, tab2 = st.tabs(["Add New Sales Entry", "Log Payment Split Details"])

        with tab1:
            st.subheader("New Sale Generation")

            if role == "Super Admin":
                branches_df = pd.read_sql("SELECT branch_id, branch_name FROM branches ORDER BY branch_name", conn)
                branch_map = dict(zip(branches_df["branch_name"], branches_df["branch_id"]))
                sel_branch_name = st.selectbox("Select Target Branch", list(branch_map.keys()))
                sel_branch_id = branch_map[sel_branch_name]
            else:
                st.info(f"Adding sale item explicitly tied to your assigned Branch ID: {branch_id}")
                sel_branch_id = branch_id

            products_df = pd.read_sql(
                "SELECT DISTINCT product_name FROM customer_sales WHERE product_name IS NOT NULL ORDER BY product_name", conn
            )
            product_list = products_df["product_name"].tolist()

            col1, col2 = st.columns(2)
            with col1:
                student_name = st.text_input("Student Name")
            with col2:
                course_name = st.selectbox("Select Course Name", product_list)

            col3, col4 = st.columns(2)
            with col3:
                mobile_number = st.text_input("Mobile Number")
            with col4:
                joining_date = st.date_input("Joining Date", value=date.today())

            gross_sales = st.number_input("Gross Sales Amount (₹)", min_value=0.0, format="%.2f")
            status = st.selectbox("Initial Order Status", ["Open", "Close"])

            if st.button("Publish Sale Entry", type="primary"):
                if not student_name or not mobile_number:
                    st.error("Please fill in all fields.")
                else:
                    try:
                        cur = conn.cursor()
                        cur.execute("""
                            INSERT INTO customer_sales
                                (branch_id, date, name, mobile_number, product_name, gross_sales, received_amount, status)
                            VALUES (%s, %s, %s, %s, %s, %s, 0, %s)
                        """, (sel_branch_id, joining_date, student_name, mobile_number, course_name, gross_sales, status))
                        conn.commit()
                        st.success("✅ Sale entry added successfully!")
                    except Exception as e:
                        conn.rollback()
                        st.error(f"Error: {e}")

        with tab2:
            st.subheader("Post Payment Installment Split")

            if role == "Super Admin":
                sales_df = pd.read_sql("""
                    SELECT sale_id, name, product_name, pending_amount
                    FROM customer_sales
                    WHERE status = 'Open' AND pending_amount > 0
                    ORDER BY sale_id DESC
                """, conn)
            else:
                sales_df = pd.read_sql("""
                    SELECT sale_id, name, product_name, pending_amount
                    FROM customer_sales
                    WHERE status = 'Open' AND pending_amount > 0 AND branch_id = %s
                    ORDER BY sale_id DESC
                """, conn, params=[branch_id])

            if sales_df.empty:
                st.info("No open sales with pending amount found.")
            else:
                sale_options = {
                    f"ID {row['sale_id']} - {row['name']} ({row['product_name']}) - ₹{row['pending_amount']} Pending": row['sale_id']
                    for _, row in sales_df.iterrows()
                }
                sel_sale_label = st.selectbox("Select Target Active Sale ID Asset", list(sale_options.keys()))
                sel_sale_id = sale_options[sel_sale_label]

                payment_method = st.selectbox("Payment Collection Channel", ["Cash", "Card", "UPI"])
                amount_paid = st.number_input("Collected Split Amount Balance (₹)", min_value=0.01, format="%.2f")
                payment_date = st.date_input("Payment Date", value=date.today())

                if st.button("Apply Payment Allocation", type="primary"):
                    try:
                        cur = conn.cursor()
                        cur.execute("""
                            INSERT INTO payment_splits (sale_id, payment_date, amount_paid, payment_method)
                            VALUES (%s, %s, %s, %s)
                        """, (sel_sale_id, payment_date, amount_paid, payment_method))
                        conn.commit()
                        st.success("✅ Payment allocated successfully!")
                    except Exception as e:
                        conn.rollback()
                        st.error(f"Error: {e}")

        conn.close()

    # ── ADVANCED SQL ENGINE ───────────────────────────────────────────────────
   # ══════════════════════════════════════════════════════════════════════════
    # PAGE 3 — ADVANCED SQL ENGINE  (Step 11)
    # ══════════════════════════════════════════════════════════════════════════
    elif page == "Advanced SQL Engine":
        conn = get_connection()

        st.markdown("## 💻 Live SQL Business Analytics Engine")
        st.write("Select and execute any of the 20 mandatory verification queries to audit records from your tables.")

        # Branch restriction note for Admin
        branch_filter_sql = "" if role == "Super Admin" else f" AND branch_id = {branch_id}"
        branch_filter_sql_cs = "" if role == "Super Admin" else f" AND cs.branch_id = {branch_id}"
        branch_filter_sql_b = "" if role == "Super Admin" else f" AND b.branch_id = {branch_id}"

        queries = {
            "1. Retrieve all records from the sales table": 
                f"SELECT * FROM customer_sales WHERE TRUE{branch_filter_sql};",

            "2. Retrieve all records from the branches table":
                f"SELECT * FROM branches" + (f" WHERE branch_id = {branch_id}" if role != "Super Admin" else "") + ";",

            "3. Retrieve all records from the payment_splits table":
                f"""SELECT ps.* FROM payment_splits ps
                    JOIN customer_sales cs ON ps.sale_id = cs.sale_id
                    WHERE TRUE{branch_filter_sql_cs};""",

            "4. Display all sales with status = 'Open'":
                f"SELECT * FROM customer_sales WHERE status = 'Open'{branch_filter_sql};",

            "5. Retrieve all sales belonging to the Chennai branch":
                f"""SELECT cs.* FROM customer_sales cs
                    JOIN branches b ON cs.branch_id = b.branch_id
                    WHERE b.branch_name = 'Chennai'{branch_filter_sql_cs};""",

            "6. Calculate the total gross sales across all branches":
                f"SELECT SUM(gross_sales) AS total_gross_sales FROM customer_sales WHERE TRUE{branch_filter_sql};",

            "7. Calculate the total received amount across all sales":
                f"SELECT SUM(received_amount) AS total_received_amount FROM customer_sales WHERE TRUE{branch_filter_sql};",

            "8. Calculate the total pending amount across all sales":
                f"SELECT SUM(pending_amount) AS total_pending_amount FROM customer_sales WHERE TRUE{branch_filter_sql};",

            "9. Count the total number of sales per branch":
                f"""SELECT b.branch_name, COUNT(cs.sale_id) AS total_sales
                    FROM branches b
                    LEFT JOIN customer_sales cs ON b.branch_id = cs.branch_id
                    WHERE TRUE{branch_filter_sql_b}
                    GROUP BY b.branch_name
                    ORDER BY total_sales DESC;""",

            "10. Find the average gross sales amount":
                f"SELECT AVG(gross_sales) AS average_gross_sales FROM customer_sales WHERE TRUE{branch_filter_sql};",

            "11. Retrieve sales details along with the branch name":
                f"""SELECT cs.sale_id, cs.name, cs.gross_sales, b.branch_name
                    FROM customer_sales cs
                    JOIN branches b ON cs.branch_id = b.branch_id
                    WHERE TRUE{branch_filter_sql_cs};""",

            "12. Retrieve sales details along with total payment received (using payment_splits)":
                f"""SELECT cs.sale_id, cs.name, cs.gross_sales,
                           COALESCE(SUM(ps.amount_paid), 0) AS total_paid
                    FROM customer_sales cs
                    LEFT JOIN payment_splits ps ON cs.sale_id = ps.sale_id
                    WHERE TRUE{branch_filter_sql_cs}
                    GROUP BY cs.sale_id, cs.name, cs.gross_sales;""",

            "13. Show branch-wise total gross sales (using JOIN & GROUP BY)":
                f"""SELECT b.branch_name, SUM(cs.gross_sales) AS total_gross_sales
                    FROM branches b
                    JOIN customer_sales cs ON b.branch_id = cs.branch_id
                    WHERE TRUE{branch_filter_sql_b}
                    GROUP BY b.branch_name
                    ORDER BY total_gross_sales DESC;""",

            "14. Display sales along with payment method used":
                f"""SELECT cs.sale_id, cs.name, ps.payment_method, ps.amount_paid
                    FROM customer_sales cs
                    JOIN payment_splits ps ON cs.sale_id = ps.sale_id
                    WHERE TRUE{branch_filter_sql_cs};""",

            "15. Retrieve sales along with branch admin name":
                f"""SELECT cs.sale_id, cs.name, b.branch_name, b.branch_admin_name
                    FROM customer_sales cs
                    JOIN branches b ON cs.branch_id = b.branch_id
                    WHERE TRUE{branch_filter_sql_cs};""",

            "16. Find sales where the pending amount is greater than 5000":
                f"SELECT * FROM customer_sales WHERE pending_amount > 5000{branch_filter_sql};",

            "17. Retrieve top 3 highest gross sales":
                f"SELECT * FROM customer_sales WHERE TRUE{branch_filter_sql} ORDER BY gross_sales DESC LIMIT 3;",

            "18. Find the branch with highest total gross sales":
                f"""SELECT b.branch_name, SUM(cs.gross_sales) AS total_gross_sales
                    FROM branches b
                    JOIN customer_sales cs ON b.branch_id = cs.branch_id
                    WHERE TRUE{branch_filter_sql_b}
                    GROUP BY b.branch_name
                    ORDER BY total_gross_sales DESC
                    LIMIT 1;""",

            "19. Retrieve monthly sales summary (group by month & year)":
                f"""SELECT EXTRACT(YEAR FROM date) AS year, EXTRACT(MONTH FROM date) AS month,
                           SUM(gross_sales) AS total_gross_sales
                    FROM customer_sales
                    WHERE TRUE{branch_filter_sql}
                    GROUP BY year, month
                    ORDER BY year, month;""",

            "20. Calculate payment method-wise total collection (Cash / UPI / Card)":
                f"""SELECT ps.payment_method, SUM(ps.amount_paid) AS total_collected
                    FROM payment_splits ps
                    JOIN customer_sales cs ON ps.sale_id = cs.sale_id
                    WHERE TRUE{branch_filter_sql_cs}
                    GROUP BY ps.payment_method;""",
        }

        st.markdown("**Choose Targeted Predefined Operational Query:**")
        sel_query_label = st.selectbox("", list(queries.keys()), label_visibility="collapsed")
        sql_to_run = queries[sel_query_label]

        st.code(sql_to_run, language="sql")

        if st.button("🔴 Execute Live Database Transaction", type="primary"):
            try:
                result_df = pd.read_sql(sql_to_run, conn)
                st.success("✅ Transaction executed with clean status compilation.")
                st.subheader("📋 Database Output Workspace Grid")
                st.dataframe(result_df, use_container_width=True)
            except Exception as e:
                st.error(f"Error: {e}")

        conn.close()