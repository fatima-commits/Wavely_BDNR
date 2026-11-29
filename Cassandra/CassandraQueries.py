# keyspace y  tablas de Cassandra

def create_cassandra_schema(session):
    session.execute("""
        CREATE KEYSPACE IF NOT EXISTS wavely
        WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1}
    """)
    session.set_keyspace("wavely")
 
    # Tabla 1 (Req 1): canción específica dentro de una sesión
    session.execute("""
        CREATE TABLE IF NOT EXISTS songs_by_session (
            session_id int,
            item_in_session int,
            artist_name text,
            song_title text,
            song_length float,
            PRIMARY KEY ((session_id), item_in_session)
        )
    """)
 
    # Tabla 2 (Req 2): canciones de un usuario en una sesión, en orden
    session.execute("""
        CREATE TABLE IF NOT EXISTS songs_by_user_session (
            user_id int,
            session_id int,
            item_in_session int,
            artist_name text,
            song_title text,
            PRIMARY KEY ((user_id, session_id), item_in_session)
        ) WITH CLUSTERING ORDER BY (item_in_session ASC)
    """)
 
    # Tabla 3 (Req 3): usuarios que escucharon una canción
    session.execute("""
        CREATE TABLE IF NOT EXISTS users_by_song (
            song_title text,
            user_id int,
            first_name text,
            last_name text,
            PRIMARY KEY ((song_title), user_id)
        )
    """)
 
    # Tabla 4 (Req 4): historial de un usuario en un día, más recientes primero
    session.execute("""
        CREATE TABLE IF NOT EXISTS plays_by_user_day (
            user_id int,
            play_date date,
            played_at timestamp,
            song_title text,
            artist_name text,
            PRIMARY KEY ((user_id, play_date), played_at)
        ) WITH CLUSTERING ORDER BY (played_at DESC)
    """)
 
    # Tabla 5 (Req 5): reproducciones diarias de un artista (columna counter)
    session.execute("""
        CREATE TABLE IF NOT EXISTS plays_by_artist_day (
            artist_id int,
            play_date date,
            play_count counter,
            PRIMARY KEY ((artist_id), play_date)
        ) WITH CLUSTERING ORDER BY (play_date ASC)
    """)
 
    # Tabla 6 (Req 6): últimas búsquedas de un usuario
    session.execute("""
        CREATE TABLE IF NOT EXISTS searches_by_user (
            user_id int,
            searched_at timestamp,
            search_query text,
            PRIMARY KEY ((user_id), searched_at)
        ) WITH CLUSTERING ORDER BY (searched_at DESC)
    """)
 
    # Tabla 7 (Req 7): canciones saltadas por un usuario en un mes
    session.execute("""
        CREATE TABLE IF NOT EXISTS skips_by_user_month (
            user_id int,
            year_month text,
            skipped_at timestamp,
            song_title text,
            artist_name text,
            seconds_played int,
            PRIMARY KEY ((user_id, year_month), skipped_at)
        ) WITH CLUSTERING ORDER BY (skipped_at DESC)
    """)
 
    # Tabla 8 (Req 8): top de canciones de un usuario en un mes
    session.execute("""
        CREATE TABLE IF NOT EXISTS top_songs_by_user_month (
            user_id int,
            year_month text,
            play_count int,
            song_title text,
            artist_name text,
            first_name text STATIC,
            last_name text STATIC,
            PRIMARY KEY ((user_id, year_month), play_count, song_title)
        ) WITH CLUSTERING ORDER BY (play_count DESC, song_title ASC)
    """)
 
    print("Keyspace y tablas de Cassandra creados correctamente.")

# Consultas (cada una lee una sola partición, sin ALLOW FILTERING)

# Req 1
def get_song_in_session(session, session_id, item_in_session):
    return session.execute(
        "SELECT artist_name, song_title, song_length FROM songs_by_session "
        "WHERE session_id = %s AND item_in_session = %s", (session_id, item_in_session)).one()

# Req 2
def get_songs_by_user_session(session, user_id, session_id):
    return list(session.execute(
        "SELECT artist_name, song_title FROM songs_by_user_session "
        "WHERE user_id = %s AND session_id = %s", (user_id, session_id)))

# Req 3
def get_users_by_song(session, song_title):
    return list(session.execute(
        "SELECT first_name, last_name FROM users_by_song WHERE song_title = %s", (song_title,)))

# Req 4
def get_plays_by_user_day(session, user_id, play_date):
    return list(session.execute(
        "SELECT played_at, song_title, artist_name FROM plays_by_user_day "
        "WHERE user_id = %s AND play_date = %s", (user_id, play_date)))

# Req 5
def get_artist_daily_plays(session, artist_id, date_from, date_to):
    return list(session.execute(
        "SELECT play_date, play_count FROM plays_by_artist_day "
        "WHERE artist_id = %s AND play_date >= %s AND play_date <= %s", (artist_id, date_from, date_to)))

# Req 6
def get_last_searches(session, user_id):
    return list(session.execute(
        "SELECT searched_at, search_query FROM searches_by_user WHERE user_id = %s LIMIT 20", (user_id,)))

# Req 7
def get_skips_by_user_month(session, user_id, year_month):
    return list(session.execute(
        "SELECT skipped_at, song_title, artist_name, seconds_played FROM skips_by_user_month "
        "WHERE user_id = %s AND year_month = %s", (user_id, year_month)))

# Req 8
def get_top_songs_by_user_month(session, user_id, year_month):
    return list(session.execute(
        "SELECT first_name, last_name, song_title, artist_name, play_count FROM top_songs_by_user_month "
        "WHERE user_id = %s AND year_month = %s", (user_id, year_month)))
