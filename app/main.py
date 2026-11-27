from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from . import store

@asynccontextmanager
async def lifespan(app: FastAPI):
    store.initialize()
    yield

app = FastAPI(title='CampusConnect DSA Engine', version='1.0.0', lifespan=lifespan,
              description='Python DSA service: adjacency-list graph, BFS, trie prefix search and heap feed merge.')

class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    name: str = Field(min_length=2, max_length=80)
    programme: str = ''; year: str = ''; bio: str = ''
class RequestIn(BaseModel): sender_id: str; receiver_id: str
class PostIn(BaseModel): author_id: str; body: str = Field(min_length=1, max_length=2000)

@app.get('/health')
def health(): return {'status':'ok','service':'CampusConnect DSA Engine'}

@app.post('/users', status_code=201)
def add_user(payload: UserIn):
    try: return store.create_user(**payload.model_dump())
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e:
        if 'UNIQUE constraint failed' in str(e): raise HTTPException(409,'Username already exists')
        raise
@app.get('/users')
def users(): return store.list_users()
@app.get('/users/{user_id}')
def user(user_id: str):
    result=store.get_user(user_id)
    if not result: raise HTTPException(404,'User not found')
    return result

@app.get('/search')
def prefix_search(q: str = Query(min_length=1), limit: int = Query(10,ge=1,le=50)):
    _,trie=store.load_indexes()
    ids=trie.search(q,limit)
    return [store.get_user(uid) for uid in ids if store.get_user(uid)]

@app.post('/connections/request')
def request_connection(payload: RequestIn):
    try: return store.send_request(payload.sender_id,payload.receiver_id)
    except LookupError as e: raise HTTPException(404,str(e))
    except ValueError as e: raise HTTPException(400,str(e))
@app.get('/connections/requests/{user_id}')
def requests_for_user(user_id: str): return store.pending_requests(user_id)
@app.post('/connections/requests/{request_id}/accept')
def accept(request_id: str):
    try: return store.accept_request(request_id)
    except LookupError as e: raise HTTPException(404,str(e))
@app.post('/connections/requests/{request_id}/reject')
def reject(request_id: str):
    try: return store.update_request(request_id,'rejected')
    except LookupError as e: raise HTTPException(404,str(e))
@app.post('/connections/requests/{request_id}/cancel')
def cancel(request_id: str):
    try: return store.update_request(request_id,'cancelled')
    except LookupError as e: raise HTTPException(404,str(e))
@app.delete('/connections/{user_a}/{user_b}')
def disconnect(user_a: str,user_b: str): return store.remove_connection(user_a,user_b)

@app.get('/connections/{user_id}')
def connections(user_id: str):
    graph,_=store.load_indexes()
    if user_id not in graph.adjacency: raise HTTPException(404,'User not found')
    return {'user_id':user_id,'degree':graph.degree(user_id),'connections':sorted(graph.adjacency[user_id])}
@app.get('/connections/{user_id}/mutual/{other_id}')
def mutual(user_id: str,other_id: str):
    graph,_=store.load_indexes()
    return {'user_id':user_id,'other_user_id':other_id,'mutual_connections':graph.mutual_connections(user_id,other_id)}
@app.get('/graph/path/{start_id}/{target_id}')
def path(start_id: str,target_id: str):
    graph,_=store.load_indexes(); result=graph.shortest_path(start_id,target_id)
    if result is None: return {'connected':False,'path':None,'degrees_of_separation':None}
    return {'connected':True,'path':result,'degrees_of_separation':len(result)-1}
@app.get('/recommendations/{user_id}')
def recommendations(user_id: str,limit: int=Query(10,ge=1,le=50)):
    graph,_=store.load_indexes()
    if user_id not in graph.adjacency: raise HTTPException(404,'User not found')
    ranked=graph.recommendations(user_id,limit)
    return [{**item,'user':store.get_user(item['user_id'])} for item in ranked]

@app.post('/posts',status_code=201)
def post(payload: PostIn):
    try: return store.create_post(payload.author_id,payload.body)
    except LookupError as e: raise HTTPException(404,str(e))
    except ValueError as e: raise HTTPException(400,str(e))
@app.get('/feed/{user_id}')
def home_feed(user_id: str,limit: int=Query(50,ge=1,le=100)):
    if not store.get_user(user_id): raise HTTPException(404,'User not found')
    return store.feed(user_id,limit)
