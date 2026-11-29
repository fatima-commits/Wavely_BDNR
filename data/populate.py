#!/usr/bin/env python3
import csv
import requests

BASE_URL = "http://localhost:8000"

def main():
    with open("songs.csv", encoding="utf-8") as fd:
        songs_csv = csv.DictReader(fd)
        for song in songs_csv:
            del song["songID"]
            song["artists"] = song["artists"].split("/")
            x = requests.post(BASE_URL+"/songs", json=song)
            if not x.ok:
                print(f"Failed to post song {x} - {song}")

if __name__ == "__main__":
    main()
