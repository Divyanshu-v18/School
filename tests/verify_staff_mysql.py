import os,sys,secrets
from pathlib import Path
from fastapi.testclient import TestClient
from mysql.connector import pooling
import argparse
import re
import mysql.connector
parser = argparse.ArgumentParser(description="Verify A21 on a dedicated disposable MySQL instance.")
parser.add_argument("--socket", type=Path, required=True)
socket = str(parser.parse_args().socket.resolve(strict=True))
root = Path(__file__).resolve().parents[1]
name = "staff_qa_" + secrets.token_hex(6)
sys.path.insert(0, str(root / "Database"))
from initialize import ordered_definitions
with mysql.connector.connect(unix_socket=socket,user="root") as conn, conn.cursor() as cur:
    cur.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    conn.database = name
    for table, ddl in ordered_definitions().items():
        if table not in ("staff_employees","staff_attendance"):
            # Reconstruct the pre-A21 payroll schema for the migration fixture.
            ddl = re.sub(r",\n  CONSTRAINT `fk_salary_(?:payment|component|profile)_employee` FOREIGN KEY [^\n,]+", "", ddl)
            cur.execute(ddl)
    cur.execute("""INSERT INTO teacher_details(teacher_id,full_name,date_of_birth,gender,category,blood_group,phone,email)
        VALUES(81,'Fixture teacher','1990-01-01','Other','General','O+','1234567881','teacher@example.invalid'),
              (82,'Fixture clerk','1990-01-01','Other','General','O+','1234567882','office@example.invalid')""")
    cur.execute("""INSERT INTO school_settings(setting_key,setting_value) VALUES
        ('staff_directory_types','{"81":"teaching","82":"non_teaching"}')""")
    cur.execute("""INSERT INTO teacher_attendance(teacher_id,teacher_name,date,status)
        VALUES(82,'Fixture clerk','2025-01-02','Present')""")
    cur.execute("""INSERT INTO salary_payments(staff_key,payroll_month,payroll_year,gross_salary,total_deductions,net_salary,breakdown,status)
        VALUES('teacher_82',1,2025,500,50,450,JSON_OBJECT('fixture',450),'Paid')""")
    cur.execute("""INSERT INTO salary_staff_payment_profiles(staff_key,bank_name,account_number)
        VALUES('teacher_82','Historical fixture','11111111')""")
    conn.commit()
    migration=(root / "reports/A21_STAFF_IDENTITY.sql").read_text()
    for statement in "\n".join(line for line in migration.splitlines() if not line.startswith("--")).split(";"):
        if statement.strip():
            cur.execute(statement)
    conn.commit()
origin='http://127.0.0.1:5500'
os.environ.update(DB_NAME=name,DB_HOST='127.0.0.1',DB_PORT='1',DB_USER='root',DB_PASSWORD='fixture',CORS_ALLOWED_ORIGINS=origin,SESSION_COOKIE_SECURE='false')
sys.path.insert(0,str(root / 'admin/backend'))
import database,main
database._POOL=pooling.MySQLConnectionPool(pool_name='staffqa',unix_socket=socket,user='root',database=name)
tag=secrets.token_hex(3)
def query(sql,args=()):
 with database.db_cursor(dictionary=True) as (c,_):
  c.execute(sql,args);return c.fetchall() if c.with_rows else c.lastrowid
from setup_first_admin import create_first_admin
username, password = "fixture@example.invalid", secrets.token_urlsafe()
create_first_admin(f"127.0.0.1:1/{name}", username, password, "Fixture administrator")
with TestClient(main.app,headers={'Origin':origin}) as client:
 def call(method,url,body=None,expected=200):
  r=client.request(method,url,json=body)
  assert r.status_code==expected,(method,url,r.status_code,r.text[:200])
  return r.json()
 call('POST','/api/auth/login',{'username':username,'password':password,'role':'admin'})
 client.headers["X-Academic-Session-Revision"] = "0"
 call("POST","/settings",{"academic_year":"2024-2025"})
 client.headers["X-Academic-Session-Revision"] = call("GET","/settings/academic-session")["session_revision"]
 n=str(int(tag,16)).zfill(8)
 basic=dict(date_of_joining='2024-06-01',full_name='Fixture '+tag,phone='21'+n,email=tag+'@example.invalid',post='Clerk',gender='Other')
 prior=query('SELECT COUNT(*) n FROM teacher_details')[0]['n']
 office=call('POST','/non-teaching-staff',basic)
 key=office['staff_key'];oid=office['staff_id']
 assert query('SELECT COUNT(*) n FROM teacher_details')[0]['n']==prior
 edited = dict(basic,post='Office Assistant')
 del edited['date_of_joining']
 call('PUT','/non-teaching-staff/'+key,edited)
 assert call('GET','/non-teaching-staff/'+key)['date_of_joining']=='2024-06-01'
 assert call('GET','/non-teaching-staff/'+key)['post']=='Office Assistant'
 throwaway=call('POST','/non-teaching-staff',basic|{'email':'second'+basic['email'],'phone':'22'+n})
 call('DELETE','/non-teaching-staff/'+throwaway['staff_key'])
 call('GET','/non-teaching-staff/'+throwaway['staff_key'],expected=404)
 teacher=call('POST','/teachers',basic|dict(email='faculty'+basic['email'],phone='23'+n,category='General',blood_group='O+',date_of_birth='1990-01-01',date_of_joining='2025-01-01',aadhar_no='1234'+n,street='Road',city='City',state='State',pincode='123456',qualification='BEd',cl=4))['teacher_id']
 vehicle=call('POST','/transport/vehicles',dict(vehicle_number=tag,model_name='Bus',capacity=20,route_name='R'))['vehicle_id']
 driver=call('POST','/transport/drivers',dict(full_name='Driver '+tag,phone='24'+n,license_number=tag,vehicle_id=vehicle))['driver_id']
 dk='driver_'+str(driver)
 assert call('GET','/non-teaching-staff/'+dk)['professional']['vehicle_number']==tag.upper() or any(x['driver_id']==driver and x['vehicle_id']==vehicle for x in call('GET','/transport/drivers'))
 ids={p['staff_key']:p for p in call('GET','/staff-attendance/roster')}
 assert ids[key]['section']==ids[dk]['section']=='non_teaching'
 assert ids['teacher_'+str(teacher)]['section']=='teaching'
 assert 82 not in [t['teacher_id'] for t in call('GET','/teachers')]
 assert {key,dk,'teacher_82'} <= {p['staff_key'] for p in call('GET','/non-teaching-staff')}
 assert call('GET','/admin/dashboard-stats')['total_teachers']==len(call('GET','/teachers'))
 qid=query("INSERT INTO classes(name,display_name) VALUES(%s,%s)",(tag,tag))
 subject=query("INSERT INTO subjects(name,normalized_name,code) VALUES(%s,%s,%s)",(tag,tag,tag))
 payload=dict(subject_id=subject,class_ids=[qid])
 call('POST','/class-subjects',payload|{'teacher_id':82},expected=404)
 call('POST','/class-subjects',payload|{'teacher_id':teacher})
 assert call('GET','/staff-attendance?staff_key=teacher_82')[0]['date']=='2025-01-02'
 keys=[key,dk,'teacher_'+str(teacher)]
 batch=[dict(staff_id=ids[k]['staff_id'],date='2025-02-04',status='Present') for k in keys]
 call('POST','/staff-attendance',batch)
 for k in keys: assert call('GET','/staff-attendance?staff_key='+k)[0]['status']=='Present'
 call('POST','/staff-attendance',[batch[1]|{'status':'Absent'}])
 assert call('GET','/staff-attendance?staff_key='+dk)[0]['status']=='Absent'
 assert call('GET','/teacher-attendance?teacher_id='+str(teacher))[0]['status']=='Present'
 call('POST','/salary/types',dict(name='Fixture '+tag,component_type='earning'))
 types=call('GET','/salary/types');head=next(t['head_id'] for t in types if t['component_type']=='earning')
 call('PUT','/salary/structure/bulk',{'items':[dict(staff_key=k,head_id=head,amount=850) for k in keys]})
 for k in keys:
  call('PUT','/salary/staff/'+k+'/bank',dict(bank_name='Fixture',account_number='12345678'))
  call('PUT','/salary/payroll',dict(staff_key=k,period='2025-02',status='Paid',payment_date='2025-02-04',payment_mode='Cash'))
  assert query('SELECT net_salary FROM salary_payments WHERE staff_key=%s',(k,))[0]['net_salary']==850
 assert query("SELECT net_salary,JSON_EXTRACT(breakdown,'$.fixture') b FROM salary_payments WHERE staff_key='teacher_82'")[0]['b']=='450'
 assert query("SELECT account_number FROM salary_staff_payment_profiles WHERE staff_key='teacher_82'")[0]['account_number']=='11111111'
 call('DELETE','/transport/drivers/'+str(driver),expected=409)
 call('DELETE','/non-teaching-staff/'+key,expected=409)
 account=call("POST","/api/auth/users",dict(username="faculty@example.invalid",display_name="Fixture faculty",password="fixture-pass-12345",role="teacher"))
 import json
 query("INSERT INTO school_settings(setting_key,setting_value) VALUES(%s,%s)",
       ("teacher_scope_"+str(account["user_id"]),json.dumps({"teacher_id":teacher,"assignments":[]})))
 call("POST","/api/auth/logout")
 call("POST","/api/auth/login",dict(username="faculty@example.invalid",password="fixture-pass-12345",role="teacher"))
 assert [r["teacher_id"] for r in call("GET","/staff-attendance/roster")]==[teacher]
 call("POST","/staff-attendance",[batch[2]])
 call("POST","/staff-attendance",[batch[1]],expected=403)
 assert call("GET","/staff-attendance?staff_key="+dk)==[]
 print('PASS staff CRUD, teacher exclusion, dashboard, subject eligibility, linked driver and vehicle, attendance/history and payroll for all three identities, original frozen payslip')
