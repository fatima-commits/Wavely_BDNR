"""Catálogo de las 24 consultas. Lo usan main.py (consola) y app.py (interfaz web)."""
from datetime import date

from Cassandra import CassandraQueries as cq
from Mongo import MongoQueries as mq
from DGraph import DgraphQueries as dq

C, M, D = "cassandra", "mongo", "dgraph"

def p(nombre, default, tipo="str", etiqueta=None):
    return {"name": nombre, "default": default, "type": tipo, "label": etiqueta or nombre}


CONVERTIR = {"str": str, "int": int, "float": float, "date": date.fromisoformat}

# Cada consulta: nombre visible, base, parámetros (con los valores del reporte) y función
CONSULTAS = [
    dict(name="Historial de reproducción por sesión", db=C, fn=cq.get_song_in_session,
         params=[p("session_id", 338, "int", "Sesión"), p("item_in_session", 4, "int", "Pista")]),
    dict(name="Canciones escuchadas por usuario en una sesión", db=C, fn=cq.get_songs_by_user_session,
         params=[p("user_id", 10, "int", "Usuario"), p("session_id", 182, "int", "Sesión")]),
    dict(name="Usuarios que escucharon una canción específica", db=C, fn=cq.get_users_by_song,
         params=[p("song_title", "Tití Me Preguntó", etiqueta="Canción")]),
    dict(name="Historial de reproducción de un usuario por día", db=C, fn=cq.get_plays_by_user_day,
         params=[p("user_id", 10, "int", "Usuario"), p("play_date", "2026-10-15", "date", "Día")]),
    dict(name="Reproducciones diarias de un artista", db=C, fn=cq.get_artist_daily_plays, view="bars",
         params=[p("artist_id", 1, "int", "Artista (id)"), p("date_from", "2026-10-01", "date", "Desde"),
                 p("date_to", "2026-10-15", "date", "Hasta")]),
    dict(name="Historial de búsquedas de un usuario", db=C, fn=cq.get_last_searches,
         params=[p("user_id", 10, "int", "Usuario")]),
    dict(name="Canciones saltadas por un usuario en un mes", db=C, fn=cq.get_skips_by_user_month,
         params=[p("user_id", 10, "int", "Usuario"), p("year_month", "2026-10", etiqueta="Mes")]),
    dict(name="Top canciones más escuchadas de un usuario en un período", db=C,
         fn=cq.get_top_songs_by_user_month,
         params=[p("user_id", 10, "int", "Usuario"), p("year_month", "2026-10", etiqueta="Mes")]),

    dict(name="Detalles de una canción específica", db=M, fn=mq.get_song_details,
         params=[p("song_id_str", "ac0000000000000000000001", etiqueta="Canción (id)")]),
    dict(name="Perfil de un artista", db=M, fn=mq.get_artist_profile, view="profile",
         params=[p("artist_id_str", "aa0000000000000000000001", etiqueta="Artista (id)")]),
    dict(name="Contenido de una playlist", db=M, fn=mq.get_playlist_content, view="playlist",
         params=[p("playlist_id_str", "ad0000000000000000000003", etiqueta="Playlist (id)")]),
    dict(name="Álbumes de un artista ordenados por fecha", db=M, fn=mq.get_albums_by_artist, view="covers",
         params=[p("artist_id_str", "aa0000000000000000000006", etiqueta="Artista (id)")]),
    dict(name="Búsqueda de canciones por texto", db=M, fn=mq.search_songs_by_text,
         params=[p("search_text", "Tití", etiqueta="Buscar")]),
    dict(name="Duración total de un álbum", db=M, fn=mq.get_album_duration_stats,
         params=[p("album_id_str", "ab0000000000000000000001", etiqueta="Álbum (id)")]),
    dict(name="Resumen del catálogo de un artista", db=M, fn=mq.get_artist_catalog_summary,
         params=[p("artist_id_str", "aa0000000000000000000006", etiqueta="Artista (id)")]),
    dict(name="Lanzamientos más recientes por género", db=M, fn=mq.get_latest_releases_by_genre, view="covers",
         params=[p("genre", "Reggaetón", etiqueta="Género")]),

    dict(name="Artistas recomendados por mi red", db=D, fn=dq.get_recommended_artists,
         params=[p("user_id", "10", etiqueta="Usuario")]),
    dict(name="Canciones de artistas relacionados", db=D, fn=dq.get_related_artist_songs,
         params=[p("user_id", "10", etiqueta="Usuario")]),
    dict(name="Grados de separación entre artistas", db=D, fn=dq.get_degrees_of_separation, view="path",
         params=[p("origen", "Bad Bunny", etiqueta="Desde"), p("destino", "Coldplay", etiqueta="Hasta")]),
    dict(name="Usuarios con gustos similares", db=D, fn=dq.get_similar_users,
         params=[p("user_id", "10", etiqueta="Usuario")]),
    dict(name="Playlists de mi red con un artista", db=D, fn=dq.get_network_playlists_with_artist,
         params=[p("user_id", "10", etiqueta="Usuario"), p("artist_name", "Taylor Swift", etiqueta="Artista")]),
    dict(name="Red de colaboraciones de un artista", db=D, fn=dq.get_collaboration_network,
         params=[p("artist_name", "Peso Pluma", etiqueta="Artista")]),
    dict(name="Amigos mutuos que siguen a un artista", db=D, fn=dq.get_mutual_friends_following,
         params=[p("user_id", "10", etiqueta="Usuario"), p("artist_name", "Karol G", etiqueta="Artista")]),
    dict(name="Conciertos dentro de cierta zona", db=D, fn=dq.get_nearby_concerts, view="concerts",
         params=[p("user_id", "10", etiqueta="Usuario"), p("lon", -103.3496, "float", "Longitud"),
                 p("lat", 20.6597, "float", "Latitud"), p("radio_m", 15000, "int", "Radio (m)")]),
]


def ejecutar(indice, conexion, valores):
    """Convierte los valores (texto) al tipo de cada parámetro y corre la consulta."""
    c = CONSULTAS[indice]
    args = [CONVERTIR[prm["type"]](valores.get(prm["name"], prm["default"])) for prm in c["params"]]
    return c["fn"](conexion, *args)
