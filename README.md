# CampusConnect Python DSA Engine

This is a companion backend for the Google AI Studio Android app. The Android UI/Firebase code is preserved in the parent project. This service implements the assignment's required algorithms in Python and exposes them through REST endpoints.

## DSA map

| Assignment requirement | Implementation |
|---|---|
| Accepted connections as undirected graph | `app/dsa.py` → `SocialGraph.adjacency: dict[str, set[str]]` |
| Shortest chain / degrees | `SocialGraph.shortest_path()` uses BFS + `collections.deque` |
| Degree of a user | `SocialGraph.degree()` |
| Mutual connections | Set intersection in `SocialGraph.mutual_connections()` |
| People you may know | Two-hop common-neighbour ranking in `SocialGraph.recommendations()` |
| Prefix search | `UserTrie` character trie |
| Newest-first home feed | `merge_newest_first()` uses `heapq` to merge per-author sorted streams |
| Persistence | SQLite tables; graph and trie are rebuilt in memory from persisted users/connections |

**Important:** SQLite stores durable records only. Graph traversal, recommendation ranking, trie search and heap merging run in Python against in-memory structures. Pending requests are directed rows; accepted connections become undirected graph edges.

## Run on Windows (PowerShell)

1. Install Python 3.11 or newer.
2. Open a terminal in `dsa_backend`.
3. Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

4. Start the API:

```powershell
uvicorn app.main:app --reload
```

5. In another terminal (same folder), optionally load demo data:

```powershell
.venv\Scripts\Activate.ps1
python seed_demo.py
```

6. Open `http://127.0.0.1:8000/docs` to try the endpoints. Health check: `http://127.0.0.1:8000/health`.

macOS/Linux activation: `source .venv/bin/activate`.

## Run tests

From `dsa_backend` with the virtual environment active:

```bash
pytest -q
```

## Suggested viva demonstrations

- Create users A, B, C and connect A–B, B–C. Ask for `/graph/path/A_ID/C_ID`: BFS returns A → B → C and 2 degrees.
- Ask `/connections/A_ID`: degree is 1.
- Search `/search?q=aar`: trie returns usernames/names with that prefix.
- Add posts for connected users, then call `/feed/A_ID`: heap merge returns newest first.
- Add A–B and B–C; recommendations for A can include C with one mutual connection.

## API quick reference

- `POST /users`, `GET /users`, `GET /users/{id}`
- `POST /connections/request` with `{ "sender_id": "...", "receiver_id": "..." }`
- `GET /connections/requests/{user_id}`
- `POST /connections/requests/{request_id}/accept|reject|cancel`
- `DELETE /connections/{user_a}/{user_b}`
- `GET /connections/{user_id}`, `GET /connections/{user_id}/mutual/{other_id}`
- `GET /graph/path/{start_id}/{target_id}`
- `GET /recommendations/{user_id}?limit=10`
- `GET /search?q=prefix`, `POST /posts`, `GET /feed/{user_id}`

## Connecting the Android app

The supplied Android project currently uses Firebase Firestore through `CampusRepository.kt`. The Python service is a separate companion API; it is **not silently wired into the Android screens** in this bundle. To make the Android app call this service, add an HTTP client (Retrofit or OkHttp) and call the endpoints above from a repository/ViewModel. For Android Emulator use `http://10.0.2.2:8000` as the API host (not `localhost`). For a physical phone, use your computer's LAN IP and ensure both devices share the network. Add the INTERNET permission if it is not already present; use HTTPS for any deployed service. Do not put secrets in the Android app.

For a real deployment, add Firebase Authentication token verification in FastAPI and enforce that the caller can only mutate their own profile/posts/requests. The demo service intentionally focuses on the academic DSA implementation and is not production-secure.
