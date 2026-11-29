import pydgraph
 
# Creación del schema e índices
def create_dgraph_schema(client):
    schema = """
    # Atributos de User
    user_id: string @index(exact) .
    first_name: string .
    last_name: string .
    email: string .
    age: int .
    created_at: datetime .
 
    # Atributos de Artist
    artist_id: string @index(exact) .
    artist_name: string @index(exact, term) .
    country: string .
    listeners: int .
 
    # Atributos de Song
    song_id: string @index(exact) .
    song_title: string .
    duration: int .
    release_date: datetime .
 
    # Atributos de Genre
    genre_name: string .
 
    # Atributos de Playlist
    playlist_id: string @index(exact) .
    playlist_name: string .
    is_public: bool @index(bool) .
 
    # Atributos de Concert
    concert_id: string @index(exact) .
    concert_name: string .
    location: geo @index(geo) .
    concert_date: datetime @index(day) .
    price: int .
 
    # Relaciones
    follows: [uid] @reverse .
    follows_artist: [uid] @reverse .
    favorite_genre: [uid] .
    liked: [uid] .
    saved: [uid] .
    created: [uid] @reverse .
    contains: [uid] .
    performs: [uid] @reverse .
    has_genre: [uid] .
    collaborated_with: [uid] .
    performs_in: [uid] @reverse .
 
    # Tipos de nodo
    type User {
        user_id
        first_name
        last_name
        email
        age
        created_at
        follows
        follows_artist
        favorite_genre
        liked
        saved
        created
    }
 
    type Artist {
        artist_id
        artist_name
        country
        listeners
        performs
        collaborated_with
        performs_in
    }
 
    type Song {
        song_id
        song_title
        duration
        release_date
        has_genre
    }
 
    type Genre {
        genre_name
    }
 
    type Playlist {
        playlist_id
        playlist_name
        is_public
        created_at
        contains
    }
 
    type Concert {
        concert_id
        concert_name
        location
        concert_date
        country
        price
    }
    """
    client.alter(pydgraph.Operation(schema=schema))
    print("Schema de Dgraph creado correctamente.")

# Consultas
import json
from datetime import date


def _run(client, query, variables=None):
    txn = client.txn(read_only=True)
    try:
        return json.loads(txn.query(query, variables=variables).json)
    finally:
        txn.discard()


# Req 1: artistas que no sigo, seguidos por al menos 3 usuarios que sí sigo
def get_recommended_artists(client, user_id, minimo=3):
    q = """query q($uid: string, $min: int) {
      var(func: eq(user_id, $uid)) { F as follows  M as follows_artist }
      var(func: uid(F)) { A as follows_artist }
      var(func: uid(A)) { c as count(~follows_artist @filter(uid(F))) }
      recomendados(func: uid(A), orderdesc: val(c)) @filter(NOT uid(M) AND ge(val(c), $min)) {
        artist_id artist_name seguidores_en_comun: val(c)
      }
    }"""
    return _run(client, q, {"$uid": str(user_id), "$min": str(minimo)})["recomendados"]


# Req 2: canciones de artistas que colaboraron con los que sigo, de mis géneros favoritos y sin "me gusta"
def get_related_artist_songs(client, user_id):
    q = """query q($uid: string) {
      var(func: eq(user_id, $uid)) {
        follows_artist { R as collaborated_with }
        G as favorite_genre
        L as liked
      }
      var(func: uid(R)) { S as performs }
      canciones(func: uid(S), first: 20) @filter(NOT uid(L) AND uid_in(has_genre, uid(G))) {
        song_id song_title
        artistas: ~performs { artist_name }
        has_genre { genre_name }
      }
    }"""
    out = []
    for s in _run(client, q, {"$uid": str(user_id)})["canciones"]:
        out.append({"song_id": s["song_id"], "song_title": s["song_title"],
                    "artist_name": ", ".join(a["artist_name"] for a in s.get("artistas", [])),
                    "genre_name": s["has_genre"][0]["genre_name"]})
    return out


# Req 3: camino más corto entre dos artistas por colaboraciones
def get_degrees_of_separation(client, origen, destino):
    q = """query q($a: string, $b: string) {
      A as var(func: eq(artist_name, $a))
      B as var(func: eq(artist_name, $b))
      P as shortest(from: uid(A), to: uid(B)) { collaborated_with }
      ruta(func: uid(P)) { uid artist_id artist_name }
    }"""
    data = _run(client, q, {"$a": origen, "$b": destino})
    if not data.get("_path_"):
        return {"ruta": [], "saltos": None}
    info = {n["uid"]: n for n in data["ruta"]}
    orden, nodo = [], data["_path_"][0]
    while nodo:
        orden.append({"artist_id": info[nodo["uid"]]["artist_id"], "artist_name": info[nodo["uid"]]["artist_name"]})
        nodo = nodo.get("collaborated_with")
        nodo = nodo[0] if isinstance(nodo, list) else nodo
    return {"ruta": orden, "saltos": len(orden) - 1}


# Req 4: usuarios que no sigo con al menos 5 artistas en común
def get_similar_users(client, user_id, minimo=5):
    q = """query q($uid: string, $min: int) {
      ME as var(func: eq(user_id, $uid)) { F as follows  M as follows_artist }
      var(func: uid(M)) { U as ~follows_artist }
      var(func: uid(U)) { c as count(follows_artist @filter(uid(M))) }
      similares(func: uid(U), orderdesc: val(c)) @filter(NOT uid(F) AND NOT uid(ME) AND ge(val(c), $min)) {
        user_id first_name last_name artistas_en_comun: val(c)
      }
    }"""
    return _run(client, q, {"$uid": str(user_id), "$min": str(minimo)})["similares"]


# Req 5: playlists públicas de usuarios que sigo con canciones de un artista
def get_network_playlists_with_artist(client, user_id, artist_name):
    q = """query q($uid: string, $artist: string) {
      var(func: eq(user_id, $uid)) { F as follows }
      var(func: eq(artist_name, $artist)) { S as performs }
      var(func: uid(F)) { P as created @filter(eq(is_public, true)) }
      var(func: uid(P)) { n as count(contains @filter(uid(S))) }
      playlists(func: uid(P), orderdesc: val(n)) @filter(ge(val(n), 1)) {
        playlist_id playlist_name
        creador: ~created { first_name last_name }
        num_canciones_artista: val(n)
      }
    }"""
    out = _run(client, q, {"$uid": str(user_id), "$artist": artist_name})["playlists"]
    for p in out:
        p["creador"] = p["creador"][0]
    return out


# Req 6: colaboradores directos (nivel 1) e indirectos (nivel 2) de un artista
def get_collaboration_network(client, artist_name):
    q = """query q($artist: string) {
      O as var(func: eq(artist_name, $artist)) { L1 as collaborated_with }
      nivel1(func: uid(O)) {
        collaborated_with @facets(num_canciones) { artist_id artist_name }
      }
      nivel2(func: uid(L1)) {
        collaborated_with @filter(NOT uid(O) AND NOT uid(L1)) @facets(num_canciones) { artist_id artist_name }
      }
    }"""
    data = _run(client, q, {"$artist": artist_name})
    res = {}
    for nivel, bloques in ((1, data["nivel1"]), (2, data["nivel2"])):
        for b in bloques:
            for a in b.get("collaborated_with", []):
                r = res.setdefault(a["artist_id"], {"artist_id": a["artist_id"], "artist_name": a["artist_name"],
                                                    "nivel": nivel, "num_colaboraciones": 0})
                if r["nivel"] == nivel:
                    r["num_colaboraciones"] += a.get("collaborated_with|num_canciones", 1)
    return sorted(res.values(), key=lambda r: (r["nivel"], -r["num_colaboraciones"]))


# Req 7: amigos mutuos que siguen a un artista
def get_mutual_friends_following(client, user_id, artist_name):
    q = """query q($uid: string, $artist: string) {
      var(func: eq(user_id, $uid)) { F as follows  R as ~follows }
      var(func: eq(artist_name, $artist)) { K as ~follows_artist }
      amigos(func: uid(F)) @filter(uid(R) AND uid(K)) { user_id first_name last_name }
    }"""
    return _run(client, q, {"$uid": str(user_id), "$artist": artist_name})["amigos"]


# Req 8: conciertos futuros de mis artistas dentro de un radio (metros)
def get_nearby_concerts(client, user_id, lon, lat, radio_m, desde=None):
    desde = (desde or date.today()).isoformat()
    q = f"""query q($uid: string, $desde: string) {{
      var(func: eq(user_id, $uid)) {{ follows_artist {{ C as performs_in }} }}
      conciertos(func: near(location, [{float(lon)}, {float(lat)}], {int(radio_m)}), orderasc: concert_date)
        @filter(uid(C) AND ge(concert_date, $desde)) {{
        concert_name concert_date country price location
        artista: ~performs_in {{ artist_name }}
      }}
    }}"""
    out = _run(client, q, {"$uid": str(user_id), "$desde": desde})["conciertos"]
    for c in out:
        c["artist_name"] = c.pop("artista")[0]["artist_name"]
    return out
