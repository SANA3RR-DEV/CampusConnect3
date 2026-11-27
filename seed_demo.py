"""Optional demo data. Safe to run repeatedly; skips if users already exist."""
from app import store
store.initialize()
if not store.list_users():
    users=[]
    for username,name,programme in [
        ('aarav','Aarav Mehta','B.Tech CSE'),('diya','Diya Rao','B.Sc Biosciences'),
        ('kabir','Kabir Shah','BA Economics'),('meera','Meera Iyer','B.Tech AI & ML'),
        ('zoya','Zoya Khan','BBA Management')]:
        users.append(store.create_user(username,name,programme,'Year 2','CampusConnect demo profile'))
    ids={u['username']:u['id'] for u in users}
    for a,b in [('aarav','diya'),('aarav','kabir'),('diya','meera'),('kabir','meera'),('meera','zoya')]:
        result=store.send_request(ids[a],ids[b]); store.accept_request(result['request_id'])
    for who,body in [('aarav','Building a campus peer-learning graph.'),('diya','Exploring computational biology.'),('meera','Working on an AI project.')]:
        store.create_post(ids[who],body)
    print('Inserted demo users, connections and posts.')
else: print('Database already contains users; no demo data inserted.')
