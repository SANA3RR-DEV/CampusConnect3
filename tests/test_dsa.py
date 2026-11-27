from app.dsa import SocialGraph, UserTrie, merge_newest_first

def sample_graph():
    g=SocialGraph()
    for uid in 'ABCDE': g.add_user(uid)
    g.add_connection('A','B'); g.add_connection('B','C'); g.add_connection('C','D'); g.add_connection('A','E'); g.add_connection('E','D')
    return g

def test_bfs_shortest_path():
    assert sample_graph().shortest_path('A','D') == ['A','E','D']
    assert sample_graph().shortest_path('A','A') == ['A']

def test_degree_mutual_and_recommendations():
    g=sample_graph()
    assert g.degree('A') == 2
    assert g.mutual_connections('B','E') == ['A']
    assert g.recommendations('A')[0]['user_id'] in {'C','D'}

def test_trie_prefix_search_and_delete():
    t=UserTrie(); t.insert('Santhosh Rao','u1'); t.insert('sana3rr','u2'); t.insert('Sanjay','u3')
    assert set(t.search('san')) == {'u1','u2','u3'}
    t.remove_user('u2')
    assert set(t.search('san')) == {'u1','u3'}

def test_heap_merge_newest_first():
    s1=[{'id':'a','created_at':30},{'id':'b','created_at':10}]
    s2=[{'id':'c','created_at':20},{'id':'d','created_at':5}]
    assert [p['id'] for p in merge_newest_first([s1,s2])] == ['a','c','b','d']
