from app import db, User, app  # import app

students = ['student3', 'student4', 'student5']

with app.app_context():   # <-- add this
    for name in students:
        u = User(username=name, role='student')
        u.set_password('1234')
        db.session.add(u)

    db.session.commit()
    print("Added students:", ', '.join(students))
