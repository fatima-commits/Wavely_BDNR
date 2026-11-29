import os
import csv
import json
from collections import Counter
from datetime import datetime
from bson.objectid import ObjectId
from connect import get_mongo_connection, get_cassandra_connection, get_dgraph_connection
from Mongo.MongoQueries import create_mongo_indexes
from Cassandra.CassandraQueries import create_cassandra_schema
from DGraph.DgraphQueries import create_dgraph_schema

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def read_csv(*path):
    with open(os.path.join(DATA_DIR, *path), mode="r", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def populate_mongodb():
    db = get_mongo_connection()

    # Limpiar colecciones previas para evitar errores
    db.songs.delete_many({})
    db.artists.delete_many({})
    db.albums.delete_many({})
    db.playlists.delete_many({})

    songs_dict = {}
    artists_dict = {}
    albums_dict = {}
    playlists_dict = {}

    for row in read_csv("mongo_data.csv"):
        song_oid = ObjectId(row["song_id"])
        artist_oid = ObjectId(row["artist_id"])
        album_oid = ObjectId(row["album_id"])

        # Documento para colección songs
        if song_oid not in songs_dict:
            songs_dict[song_oid] = {
                "_id": song_oid,
                "title": row["song_title"],
                "duration_ms": int(row["duration_ms"]),
                "release_date": datetime.strptime(row["song_release_date"], "%Y-%m-%d"),
                "genre": row["genre"],
                "artist": {
                    "artist_id": artist_oid,
                    "name": row["artist_name"]
                },
                "album": {
                    "album_id": album_oid,
                    "name": row["album_title"],
                    "cover_url": row["cover_url"]
                }
            }

        # Documento para colección artists
        if artist_oid not in artists_dict:
            artists_dict[artist_oid] = {
                "_id": artist_oid,
                "name": row["artist_name"],
                "biography": row["biography"],
                "monthly_listeners": int(row["monthly_listeners"]),
                "social_links": row["social_links"].split("|")
            }

        # Documento para colección albums
        if album_oid not in albums_dict:
            albums_dict[album_oid] = {
                "_id": album_oid,
                "title": row["album_title"],
                "artist_id": artist_oid,
                "artist_name": row["artist_name"],
                "release_date": datetime.strptime(row["album_release_date"], "%Y-%m-%d"),
                "album_type": row["album_type"],
                "genre": row["genre"],
                "cover_url": row["cover_url"]
            }

        # Documento para colección playlists (las canciones sin playlist traen playlist_id vacío)
        if not row["playlist_id"]:
            continue
        playlist_oid = ObjectId(row["playlist_id"])
        if playlist_oid not in playlists_dict:
            playlists_dict[playlist_oid] = {
                "_id": playlist_oid,
                "name": row["playlist_name"],
                "description": row["playlist_desc"],
                "owner_id": ObjectId(row["owner_id"]),
                "is_public": row["is_public"].lower() == "true",
                "tracks": []
            }

        playlists_dict[playlist_oid]["tracks"].append({
            "song_id": song_oid,
            "title": row["song_title"],
            "artist_name": row["artist_name"],
            "date_added": datetime.strptime(row["date_added"], "%Y-%m-%d")
        })

    # Inserción en MongoDB
    if songs_dict:
        db.songs.insert_many(list(songs_dict.values()))
    if artists_dict:
        db.artists.insert_many(list(artists_dict.values()))
    if albums_dict:
        db.albums.insert_many(list(albums_dict.values()))
    if playlists_dict:
        db.playlists.insert_many(list(playlists_dict.values()))

    # Creación de los índices definidos en el reporte
    create_mongo_indexes(db)
    print("Datos e índices de MongoDB cargados correctamente.")


def populate_cassandra():
    from cassandra.concurrent import execute_concurrent_with_args

    session = get_cassandra_connection()
    create_cassandra_schema(session)

    # Vaciar tablas para que la carga se pueda repetir (sobre todo el counter)
    for tabla in ["songs_by_session", "songs_by_user_session", "users_by_song", "plays_by_user_day",
                  "plays_by_artist_day", "searches_by_user", "skips_by_user_month", "top_songs_by_user_month"]:
        session.execute(f"TRUNCATE {tabla}")

    def cargar(cql, filas):
        # Inserción concurrente: más rápida que BATCH cuando las filas van a particiones distintas
        execute_concurrent_with_args(session, session.prepare(cql), filas, concurrency=50, raise_on_first_error=True)

    plays = read_csv("cassandra", "plays.csv")
    for p in plays:
        p["user_id"] = int(p["user_id"])
        p["session_id"] = int(p["session_id"])
        p["item_in_session"] = int(p["item_in_session"])
        p["artist_id"] = int(p["artist_id"])
        p["song_length"] = float(p["song_length"])
        p["played_at"] = datetime.fromisoformat(p["played_at"])

    # Cada reproducción se repite en las tablas que la consultan
    cargar("INSERT INTO songs_by_session (session_id, item_in_session, artist_name, song_title, song_length) "
           "VALUES (?, ?, ?, ?, ?)",
           [(p["session_id"], p["item_in_session"], p["artist_name"], p["song_title"], p["song_length"]) for p in plays])
    cargar("INSERT INTO songs_by_user_session (user_id, session_id, item_in_session, artist_name, song_title) "
           "VALUES (?, ?, ?, ?, ?)",
           [(p["user_id"], p["session_id"], p["item_in_session"], p["artist_name"], p["song_title"]) for p in plays])
    cargar("INSERT INTO users_by_song (song_title, user_id, first_name, last_name) VALUES (?, ?, ?, ?)",
           [(p["song_title"], p["user_id"], p["first_name"], p["last_name"]) for p in plays])
    cargar("INSERT INTO plays_by_user_day (user_id, play_date, played_at, song_title, artist_name) "
           "VALUES (?, ?, ?, ?, ?)",
           [(p["user_id"], p["played_at"].date(), p["played_at"], p["song_title"], p["artist_name"]) for p in plays])

    # Counter: +1 por cada reproducción
    cargar("UPDATE plays_by_artist_day SET play_count = play_count + 1 WHERE artist_id = ? AND play_date = ?",
           [(p["artist_id"], p["played_at"].date()) for p in plays])

    searches = read_csv("cassandra", "searches.csv")
    cargar("INSERT INTO searches_by_user (user_id, searched_at, search_query) VALUES (?, ?, ?)",
           [(int(s["user_id"]), datetime.fromisoformat(s["searched_at"]), s["search_query"]) for s in searches])

    skips = read_csv("cassandra", "skips.csv")
    cargar("INSERT INTO skips_by_user_month (user_id, year_month, skipped_at, song_title, artist_name, seconds_played) "
           "VALUES (?, ?, ?, ?, ?, ?)",
           [(int(s["user_id"]), s["skipped_at"][:7], datetime.fromisoformat(s["skipped_at"]),
             s["song_title"], s["artist_name"], int(s["seconds_played"])) for s in skips])

    # Top del mes: totales calculados al "cerrar el mes" (un counter no puede ser clustering key)
    conteos = Counter((p["user_id"], p["played_at"].strftime("%Y-%m"), p["song_title"], p["artist_name"])
                      for p in plays)
    nombres = {p["user_id"]: (p["first_name"], p["last_name"]) for p in plays}
    cargar("INSERT INTO top_songs_by_user_month (user_id, year_month, play_count, song_title, artist_name, "
           "first_name, last_name) VALUES (?, ?, ?, ?, ?, ?, ?)",
           [(u, ym, n, t, a, *nombres[u]) for (u, ym, t, a), n in conteos.items()])

    print("Datos de Cassandra cargados correctamente.")


def populate_dgraph():
    import pydgraph

    client = get_dgraph_connection()
    client.alter(pydgraph.Operation(drop_all=True))
    create_dgraph_schema(client)

    nodos = {}  # "user_10" -> documento JSON con blank node "_:user_10"

    def nodo(clave, tipo, **attrs):
        nodos[clave] = {"uid": f"_:{clave}", "dgraph.type": tipo, **attrs}

    for r in read_csv("dgraph", "users.csv"):
        nodo(f"user_{r['user_id']}", "User", user_id=r["user_id"], first_name=r["first_name"],
             last_name=r["last_name"], email=r["email"], age=int(r["age"]), created_at=r["created_at"])
    for r in read_csv("dgraph", "artists.csv"):
        nodo(f"artist_{r['artist_id']}", "Artist", artist_id=r["artist_id"], artist_name=r["artist_name"],
             country=r["country"], listeners=int(r["listeners"]))
    for r in read_csv("dgraph", "songs.csv"):
        nodo(f"song_{r['song_id']}", "Song", song_id=r["song_id"], song_title=r["song_title"],
             duration=int(r["duration"]), release_date=r["release_date"])
    for r in read_csv("dgraph", "genres.csv"):
        nodo(f"genre_{r['genre_id']}", "Genre", genre_name=r["genre_name"])
    for r in read_csv("dgraph", "playlists.csv"):
        nodo(f"playlist_{r['playlist_id']}", "Playlist", playlist_id=r["playlist_id"],
             playlist_name=r["playlist_name"], is_public=r["is_public"].lower() == "true",
             created_at=r["created_at"])
    for r in read_csv("dgraph", "concerts.csv"):
        nodo(f"concert_{r['concert_id']}", "Concert", concert_id=r["concert_id"], concert_name=r["concert_name"],
             concert_date=r["concert_date"], country=r["country"], price=int(r["price"]),
             location={"type": "Point", "coordinates": [float(r["longitude"]), float(r["latitude"])]})

    for r in read_csv("dgraph", "relations.csv"):
        destino = {"uid": f"_:{r['target']}"}
        if r["num_canciones"]:
            destino[f"{r['relation']}|num_canciones"] = int(r["num_canciones"])  # facet
        nodos[r["source"]].setdefault(r["relation"], []).append(destino)

    txn = client.txn()
    try:
        txn.mutate(set_obj=list(nodos.values()))
        txn.commit()
    finally:
        txn.discard()
    print("Datos de Dgraph cargados correctamente.")


if __name__ == "__main__":
    print("Iniciando scripts de población...")
    populate_mongodb()
    populate_cassandra()
    populate_dgraph()