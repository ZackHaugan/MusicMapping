import json
import spotipy
import pandas
import csv
import datetime
import os
import pyperclip
import requests
from bs4 import BeautifulSoup
from secrets import username, client_id, client_secret # privacy of apis

# generate spotify token FOR MUSIC MAPS
scope = "user-library-read playlist-modify-public"
redirect_uri = 'https://example.com/callback'

token = spotipy.util.prompt_for_user_token(
          username = username, scope = scope,
          client_id = client_id, client_secret = client_secret,
          redirect_uri = redirect_uri)
spotify = spotipy.Spotify(auth=token)


# open a web socket for Apple Music
sess = requests.Session()

# JSON Functions
def saveJson() -> None:
    with open('data.json', 'w') as f:
        json.dump(data, f)

def getJson() -> None:
    if not os.path.exists('data.json'):
        with open('data.json', 'w') as f:
            f.write("{}")
    with open('data.json', "r") as f:
        global data
        data = json.load(f)


# Establish data object
global data 
getJson()

def loading_bar(pretext, current, total, barWidth):
    print(f"\r{' '*(len(pretext)+len(str(current))+len(str(total))+barWidth+7+9+0)}",end='')
    print(f"\r{pretext} ({current}/{total}): [{(('█'*((barWidth*current)//total))+[[' ','▏','▎','▍','▌','▋','▊','▉'][((8*barWidth*current)//total)%8],''][current==total]).ljust(barWidth)}] {round(100*current/total,2)}%", end=['','\n'][current==total])


def makePlaylistFromUser(user_id:str, just_info:bool=False, allow_spotify:bool = False) -> tuple:
    """returns the id of a playlist containing every unique playlist of the given user id, as well
    as th enumber of public playlists searched"""

    # get just the user id
    user_id = user_id.removeprefix("https://open.spotify.com/user/")
    extra = user_id.find("?si=")
    if extra != -1:
        user_id = user_id[:extra]
    
    # get nessesary user/time information
    user_info = spotify.user(user_id)
    current_time = datetime.datetime.now()

    # check to make sure user playlist does not exist
    results = spotify.user_playlists(username)
    music_maps_playlists = results['items']

    while results['next']:
        results = spotify.next(results)
        music_maps_playlists.extend(results['items'])

    update = False
    for playlist in music_maps_playlists:
        if playlist['description'].endswith(user_id):
            # playlist has previously been made
            update = True
            user_playlist_id = playlist['id']

            if just_info:
                # return just the number of public playlists and the id of the singular playlist
                start = playlist['description'].rindex("&#x27;s") + 8
                end = playlist['description'].index(" public playlist", start)
                return user_playlist_id, int(playlist['description'][start:end]), False

            break
    
    if update:
        # we are updating the user's playlists 
        
        # get all of the tracks that are in the playlist
        results = spotify.playlist_tracks(user_playlist_id)
        tracks = results['items']

        # Loops to ensure I get every track of the playlist
        while results['next']:
            results = spotify.next(results)
            tracks.extend(results['items'])

        # create set of all tracks alraedy in playlist
        existing_tracks = {track['track']['id'] for track in tracks}


    # get all tracks that are in the user's playlists

    # get all of the users public playlists
    results = spotify.user_playlists(user_id)
    user_playlists = results['items']

    while results['next']:
        results = spotify.next(results)
        user_playlists.extend(results['items'])
    
    # filter out playlists that were not created by the user
    if not allow_spotify:
        user_playlists_ids = [playlist['id'] for playlist in user_playlists if playlist['owner']['id'] == user_id]
    else:
        user_playlists_ids = [playlist['id'] for playlist in user_playlists]
    
    new_tracks = set()

    for i, playlist_id in enumerate(user_playlists_ids):

        loading_bar("Searching User Playlist", i + 1, len(user_playlists_ids), 40)

        results = spotify.playlist_tracks(playlist_id)
        tracks = results['items']

        # Loops to ensure I get every track of the playlist
        while results['next']:
            results = spotify.next(results)
            tracks.extend(results['items'])
        for track in tracks:
            if (track['track'] is None) or ('is_playable' in track['track'] and track['track']['is_playable'] == False):
                continue
            else:
                new_tracks.add(track['track']['id'])

    group_max = 100
    changed = True

    if update:
        # adding any new songs, removing any songs that were removed from playlists
        tracks_to_remove = [e for e in list(existing_tracks - new_tracks) if e is not None]
        tracks_to_remove_group = [tracks_to_remove[i:i+group_max] for i in range(0, len(tracks_to_remove), group_max)]
        tracks_to_add = [e for e in list(new_tracks - existing_tracks) if e is not None]
        tracks_to_add_group = [tracks_to_add[i:i+group_max] for i in range(0, len(tracks_to_add), group_max)]

        if not tracks_to_remove and not tracks_to_add:
            changed = False

        for group in tracks_to_remove_group:
            spotify.user_playlist_remove_all_occurrences_of_tracks(username, user_playlist_id, group)
        for group in tracks_to_add_group:
            print(group)
            spotify.user_playlist_add_tracks(username, user_playlist_id, group)
        
        desc = f"All of the songs from {user_info['display_name']}'s {len(user_playlists_ids)} public playlist{'s' if len(user_playlists_ids) > 1 else ''} (as of {current_time.month}-{current_time.day}-{current_time.year%100} {current_time.strftime('%H:%M')}) {user_info['external_urls']['spotify']}"
        pyperclip.copy(desc)
        print("Description copied to clipboard in case of spotify api error")

        spotify.user_playlist_change_details(username, user_playlist_id, description=desc)

        print(f"Updated {user_info['display_name']}'s playlist (+{len(tracks_to_add)}, -{len(tracks_to_remove)}) total tracks: {len(new_tracks)}")

    else:
        # create new playlist
        desc = f"All of the songs from {user_info['display_name']}'s {len(user_playlists_ids)} public playlist{'s' if len(user_playlists_ids) > 1 else ''} (as of {current_time.month}-{current_time.day}-{current_time.year%100} {current_time.strftime('%H:%M')}) {user_info['external_urls']['spotify']}"
        pyperclip.copy(desc)
        print("Description copied to clipboard in case of spotify api error")

        user_playlist_id = spotify.user_playlist_create(username, user_info['display_name'], description=desc)['id']

        tracks_to_add = [e for e in list(new_tracks) if e is not None]
        tracks_to_add_group = [tracks_to_add[i:i+group_max] for i in range(0, len(tracks_to_add), group_max)]

        for group in tracks_to_add_group:
            spotify.user_playlist_add_tracks(username, user_playlist_id, group)

        print(f"Created new playlist for {user_info['display_name']}, total tracks: {len(new_tracks)}")


    return user_playlist_id, len(user_playlists_ids), changed


def artistCountsFromPlaylist(playlist_id:str, service:str = "Spotify") -> dict:
    """returns dictionary of artists from the target playlist(s) with counts for frequency"""


    artists = {}

    if service == "Spotify":
        # Spotify Playlist

        # get just the playlist id
        playlist_id = playlist_id.removeprefix("https://open.spotify.com/playlist/")
        extra = playlist_id.find("?si=")
        if extra != -1:
            playlist_id = playlist_id[:extra]



        results = spotify.playlist_tracks(playlist_id)
        tracks = results['items']

        # Loops to ensure I get every track of the playlist
        while results['next']:
            results = spotify.next(results)
            tracks.extend(results['items'])

        for song in tracks:
            for artist in song['track']['artists']:
                try:
                    artists[artist['id']]+=1
                except KeyError:
                    artists[artist['id']]=1
    
    elif service == "Apple Music":
        # Apple Music Playlist (must use web socket)

        if isinstance(playlist_id, str):
            playlist_id = [playlist_id]
        elif isinstance(playlist_id, tuple):
            playlist_id = list(playlist_id)

        apple_artists = {}

        for i, pid in enumerate(playlist_id):
            loading_bar("Searching User Playlist", i + 1, len(playlist_id), 40)

            # ensure the url is valid
            if not pid.startswith("https://music.apple.com/us/playlist/"):
                pid = "https://music.apple.com/us/playlist/" + pid

            page = BeautifulSoup(sess.get(pid).text, 'lxml')
            songs = page.find_all("div", attrs={"class": "songs-list-row"})


            for song in songs:
                song_artists = (a.string for a in song.find("div", {"class": "songs-list__col--secondary"}).find_all("a"))
                for artist in song_artists:
                    if artist in apple_artists:
                        apple_artists[artist]['count'] += 1
                    else:
                        song_name = song.find("div", {"class": "songs-list-row__song-name"}).string.removesuffix('...')
                        album_name = song.find("div", {"class": "songs-list__col--tertiary"}).find('a').string.removesuffix('...')
                        #TODO remove endings like ' - EP' or ' - Single'
                        apple_artists[artist]={'song':song_name, 'album':album_name, 'count':1}
        
        failed_matches = []

        # now that we have a dictionary of plaintext names, an example song, and counts, translate into spotify data
        for i, artist in enumerate(apple_artists):
            loading_bar("Finding Spotify Equivalents", i+1, len(apple_artists), 40)
            # get first 3 search results of artist and song
            poss_track_matches = spotify.search(f"{artist} - {apple_artists[artist]['song']}", 3, type='track')['tracks']['items']
            match = False
            for poss in poss_track_matches:
                poss_album = poss['album']['name']
                for poss_artist in poss['artists']:
                    # TODO make better scoring system (all to lowercase, prioritize artist name, clean up all inputs for comparison, etc)
                    score = (artist.lower() == poss_artist['name'].lower()) + (apple_artists[artist]['song'].lower() in poss['name'].lower() or poss['name'].lower() in apple_artists[artist]['song'].lower()) + (apple_artists[artist]['album'].lower() in poss_album.lower() or poss_album.lower() in apple_artists[artist]['album'].lower())
                    if score >= 2 and len(poss['artists']) == 1:
                        match = True
                        artists[poss_artist['id']] = apple_artists[artist]['count']
                        break

                if match:
                    break
            
            # if we were unable to find a spotify match in the first three searches of the artist and track, add to list to be resolved later
            if not match:
                failed_dict = apple_artists[artist]
                failed_dict['artist'] = artist
                failed_matches.append(failed_dict)
        

        # once we have attempted to find matches for all of the artists, sort out the failed matches
        failed_matches.sort(key=lambda a:a['count'], reverse=True)

        print("\nPlease find and paste spotify links for the below artists (leave blank if you cannot find them)")
        for i, fail in enumerate(failed_matches):
            pyperclip.copy(f"{fail['artist']} - {fail['song']}")
            url = input(f"{i+1}/{len(failed_matches)}: ({fail['count']}) {fail['artist']} - {fail['song']} from {fail['album']}: ")
            url = url.removeprefix("https://open.spotify.com/artist/")
            extra = url.find("?si=")
            if extra != -1:
                url = url[:extra]

            if url:
                artists[url] = fail['count']
            
        

    elif service == "YouTube Music":
        return NotImplementedError()
    
    else:
        return ValueError(f"Service {service} not recognized, must be either 'Spotify', 'Apple Music', or 'YouTube Music'")


    return artists


def artistInfo(artist_counts:dict, related_limit:int=20) -> dict:
    """Returns dictionary of id's (keys) containing useful artist info in dictionary form"""
    artist_set = set(artist_counts.keys())
    info = {}
    total_artists = len(artist_counts)

    for i, (id, count) in enumerate(artist_counts.items()):
        loading_bar("Retrieving artist info", i+1, total_artists, 40)
        artist_data = spotify.artist(id)
        artist_related = spotify.artist_related_artists(id)['artists'][:related_limit]
        info[id] = {
            'name':artist_data['name'],
            'followers':artist_data['followers']['total'],
            'popularity':artist_data['popularity'],
            'genres':artist_data['genres'],
            'count':count,
            'related':[(related_artist['id'], related_limit - i) for i, related_artist in enumerate(artist_related) if related_limit-i>0 and related_artist['id'] in artist_set]
        }
    return info


def makeEdges(artist_info:dict, filename:str="edges") -> None:
    sources = []
    targets = []
    weights = []
    total_artists = len(artist_info)
    for i, (artist_id, info) in enumerate(artist_info.items()):
        loading_bar("Making edges.xlsx file from data", i+1, total_artists, 40)

        for related_artist, weight in info['related']:
            sources.append(artist_id)
            targets.append(related_artist)
            weights.append(weight)
        
    pandas.DataFrame(list(zip(sources, targets, weights)), columns=["Source", "Target", "Weight"]).to_excel(f"{filename}.xlsx", index=False)
    print(f"{filename}.xlsx file created ({len(sources)} edges)")


def makeNodes(artist_info:dict, filename:str="nodes") -> None:
    counts = []
    ids = []
    names = []
    followers = []
    popularities = []
    total_artists = len(artist_info)
    for i, (artist_id, info) in enumerate(artist_info.items()):
        loading_bar("Making nodes.xlsx file from data", i+1, total_artists, 40)
        ids.append(artist_id)
        names.append(info['name'])
        followers.append(info['followers'])
        popularities.append(info['popularity'])
        counts.append(info['count'])

    pandas.DataFrame(list(zip(ids, names, followers, popularities, counts)), columns=["Id", "Label", "Followers", "Popularity", "Count"]).to_excel(f"{filename}.xlsx", index=False)
    print(f"{filename}.xlsx file created ({len(counts)} nodes)")


def create_genres(modularity_filename:str, colored_communities:int=None):
    getJson()
    mod_classes = {}
    with open(modularity_filename, 'r', encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            mod_class = int(row['modularity_class'])
            if mod_class in mod_classes:
                mod_classes[mod_class]['artists'].append([data[row['Id']]['name'], int(row['count']), row['Id']])
            else:
                mod_classes[mod_class] = {'artists':[[data[row['Id']]['name'], int(row['count']), row['Id']]], 'genres':{}}
    getJson()

    # sort classes so that classed with more artists are first
    sorted_classes = dict(sorted(mod_classes.items(), key=lambda e:len(e[1]['artists']), reverse=True))

    # sort artist lists so that artists with higehr counts are first
    for mod_class in sorted_classes:
        sorted_classes[mod_class]['artists'].sort(key=lambda e:e[1], reverse=True)

    if colored_communities is not None:
        if len(sorted_classes) < colored_communities:
            raise ValueError(f"Provided number of colored communities ({colored_communities}) is greater than the number of modularity classes ({len(sorted_classes)})")
        for _ in range(len(sorted_classes) - colored_communities):
            sorted_classes.popitem()

    total_covered_artists = 0
    total_artists = 0

    print_str = "Color   Genre               Artists\n"
    print("Color   Genre               Artists")
    for mod_class, info in sorted_classes.items():
        total_artists += len(info['artists'])
        for i, artist in enumerate(info['artists']):
            artist_data = data[artist[2]]
            genre_list = artist_data['genres']
            # add set of genres to the artist list
            mod_classes[mod_class]['artists'][i].append(set(genre_list))
            for genre in genre_list:
                if genre in info['genres'].keys():
                    mod_classes[mod_class]['genres'][genre] += 1
                else:
                    mod_classes[mod_class]['genres'][genre] = 1
        ordered_genre_list = sorted(mod_classes[mod_class]['genres'].items(), key=lambda e:e[1], reverse=True)
        ordered_genre_list = [list(e) for e in ordered_genre_list]
        line, score = calculateKeyRow(ordered_genre_list, mod_classes[mod_class]['artists'])
        total_covered_artists += score
        print_str += line + '\n'
        print(f"{line.ljust(60)} ({round(100 * score / len(info['artists']), 2)}% - {score}/{len(info['artists'])})")

    print_str += "████\tN/A                 Outliers"
    print("████\tN/A                 Outliers")
    pyperclip.copy(print_str)
    print(f"\nTotal Grade: {round(100 * total_covered_artists / total_artists, 2)}, Key copied to Clipboard!\n")
        

def calculateKeyRow(genres, artists) -> tuple:
    """This function is designed to calculate the best fitting genres and artists of a particular modularity class
    Returns the string representation of the row of the key"""

    # limits
    genre_limit = 18 # space limit 20
    artist_limit = 32

    # make all genres capitalized and shortened
    replacements = {
        # length-altering
        "Alternative":"Alt",
        "Drum And Bass":"DnB",

        # capitalization-altering
        "R&b":"R&B",
        "Hip Hop":"Hip-Hop",
        "Uk":"UK",
        "Dnb":"DnB",
        "Ccm":"CCM",
        "Nyc":"NYC"
    }
    
    # replace all genres in genre list
    for i in range(len(genres)):
        genres[i][0] = genres[i][0].title()
        for term, replacement in replacements.items():
            genres[i][0] = genres[i][0].replace(term, replacement)

    # replace all genres in artist list
    for i in range(len(artists)):
        corrected_genre_set = set()
        for j in range(len(artists[i][3])):
            genre_text = artists[i][3].pop().title()
            for term, replacement in replacements.items():
                genre_text = genre_text.replace(term, replacement)
            corrected_genre_set.add(genre_text)
        artists[i][3] = corrected_genre_set

    
    # genre is scored off the total number of artists the selected genre(s) cover plus the total amount of genres used (rewards more) (limit 2)
    genre_string = ""
    genre_score = -1
    genre_set = set()
    for i in range(len(genres)):
        # try singular genre
        if len(genres[i][0]) <= genre_limit and genres[i][1] + 1 > genre_score:
            genre_string = genres[i][0]
            genre_score = genres[i][1] + 1
            genre_set = {genres[i][0]}

        for j in range(i + 1, len(genres)):
            # try two genres

            # calculate score
            test_genres = {genres[i][0], genres[j][0]}
            test_genres_score = sum(len(test_genres & a[3]) > 0 for a in artists) + 2

            if len(genres[i][0])+len(genres[j][0])+1 <= genre_limit and test_genres_score > genre_score:
                genre_string = f"{genres[i][0]}/{genres[j][0]}"
                genre_score = test_genres_score
                genre_set = {genres[i][0], genres[j][0]}
    

    # artist is scored off of the sum of the artist count multiplied by (the number of shared genres + 1) (limit 4)
    artist_string = ""
    artist_score = -1
    for i in range(len(artists)):
        # try singular artist
        if len(artists[i][0]) <= artist_limit and artists[i][1]*(len(artists[i][3]&genre_set)+1) > artist_score:
            artist_string = artists[i][0]
            artist_score = artists[i][1]*(len(artists[i][3]&genre_set)+1)
        
        for j in range(i + 1, len(artists)):
            # try 2 artists
            
            score = artists[i][1]*(len(artists[i][3]&genre_set)+1) + artists[j][1]*(len(artists[j][3]&genre_set)+1)
            if len(artists[i][0])+len(artists[j][0])+2 < artist_limit and score > artist_score:
                artist_string = f"{artists[i][0]}, {artists[j][0]}"
                artist_score = score
            
            for k in range(j + 1, len(artists)):
                # try 3 artists
            
                score = artists[i][1]*(len(artists[i][3]&genre_set)+1) + artists[j][1]*(len(artists[j][3]&genre_set)+1) + artists[k][1]*(len(artists[k][3]&genre_set)+1)
                if len(artists[i][0])+len(artists[j][0])+len(artists[k][0])+4 < artist_limit and score > artist_score:
                    artist_string = f"{artists[i][0]}, {artists[j][0]}, {artists[k][0]}"
                    artist_score = score
                
                for l in range(k + 1, len(artists)):
                    # try 4 artists
                
                    score = artists[i][1]*(len(artists[i][3]&genre_set)+1) + artists[j][1]*(len(artists[j][3]&genre_set)+1) + artists[k][1]*(len(artists[k][3]&genre_set)+1) + artists[l][1]*(len(artists[l][3]&genre_set)+1)
                    if len(artists[i][0])+len(artists[j][0])+len(artists[k][0])+len(artists[l][0])+6 < artist_limit and score > artist_score:
                        artist_string = f"{artists[i][0]}, {artists[j][0]}, {artists[k][0]}, {artists[l][0]}"
                        artist_score = score
    


    genre_coverage = sum(len(genre_set & a[3]) > 0 for a in artists)
    tab = "\t"
    return f"████{tab}{genre_string.ljust(20)}{artist_string}", genre_coverage


def makeStatistics(modularity_filename, singular_playlist, public_playlist_count, colored_communities, service:str = "Spotify", ):
    
    # loop through modularity class file for stats
    total_mod_classes = 0
    final_artist_count = 0
    total_connections = 0
    highest_freq_artist = ""
    highest_freq_count = -1
    second_highest_freq_artist = ""
    second_highest_freq_count = -2
    most_popular_artist = ""
    most_popular_followers = -1
    least_popular_artist = ""
    least_popular_followers = 1e10
    most_interconnected_artist = ""
    most_interconnected_count = -1

    with open(modularity_filename, 'r', encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_mod_classes = max(total_mod_classes, int(row['modularity_class']) + 1)
            final_artist_count += 1
            total_connections += int(row['Degree'])
            test_count = int(row['count'])
            
            if test_count > highest_freq_count:
                second_highest_freq_count, second_highest_freq_artist = highest_freq_count, highest_freq_artist
                highest_freq_count, highest_freq_artist = test_count, row['Label']
            elif test_count > second_highest_freq_count:
                second_highest_freq_count, second_highest_freq_artist = test_count, row['Label']
            
            test_followers = int(row['followers'])
            if test_followers > most_popular_followers:
                most_popular_artist = row['Label']
                most_popular_followers = test_followers
            if test_followers < least_popular_followers:
                least_popular_artist = row['Label']
                least_popular_followers = test_followers

            if int(row['Degree']) > most_interconnected_count:
                most_interconnected_artist = row['Label']
                most_interconnected_count = int(row['Degree'])
        
    total_connections //= 2

    # get number of artists
    getJson()
    initial_artist_count = len(data)


    if service == "Spotify":
        # get number of songs on playlist
        results = spotify.playlist_tracks(singular_playlist)
        tracks = results['items']

        # Loops to ensure I get every track of the playlist
        while results['next']:
            results = spotify.next(results)
            tracks.extend(results['items'])

        number_of_tracks = len(tracks)
    
        # get subtitle information
        desc = spotify.user_playlist(username, singular_playlist)['description']
        end = desc.rindex(")")
        start = desc.rindex("(as of ") + 7

        time_string = desc[end-5:end]
        date = desc[start:end-6].split('-')
        month = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][int(date[0])-1]

        subtitle = f"Made by Zack Haugan (zackmusicmaps@gmail.com)\nData recorded at {time_string} on {month} {date[1]}, 20{date[2]}\n\n"

    elif service == "Apple Music":
        # TODO figure out how to do total number of tracks by scraping playlist sites
        #TODO figure out how to teh subtitle including current date and time
        pass



    
    stats = f"Statistics\nPublic Playlists: {public_playlist_count}\nSongs Analyzed: {number_of_tracks}\nTotal Artist Count: {initial_artist_count}\nFinal Artist Count (Dots): {final_artist_count}\nTotal Connections (Lines): {total_connections}\nUnique Communities (Color Groups): {colored_communities}\nOutlier Communities (Gray Color Groups): {total_mod_classes - colored_communities}\nHighest Frequency Artist: {highest_freq_artist} ({highest_freq_count} songs)\nSecond Highest Frequency Artist: {second_highest_freq_artist} ({second_highest_freq_count} songs)\nMost Popular Artist: {most_popular_artist} ({most_popular_followers} followers)\nMost Underground Artist: {least_popular_artist} ({least_popular_followers} followers)\nMost Interconnected Artist: {most_interconnected_artist} ({most_interconnected_count} connections)"

    print(stats)

    with open('info.txt', 'w') as f:
        f.write(subtitle + stats)
    
    print("\nStatistics and subtitle updated in info.txt\n")


def spotify_workflow(user_id:str = "XXXX", colored_communities:int = 8888, allow_spotify:bool = False):
    global data
    if user_id == "XXXX":
        print("Update the Spotify User Id to match that of the customer")

    elif not os.path.exists('ModularityClassData.csv'):
        singular_playlist, public_playlist_count, changes = makePlaylistFromUser(user_id, False, allow_spotify)
        if changes:
            data = artistInfo(artistCountsFromPlaylist(singular_playlist, "Spotify"), 20)
            saveJson()
            makeEdges(data,"edges20")
            makeNodes(data,"nodes20")

        print("Make graph and save modularity class data")

    elif colored_communities == 8888:
        print("Update the number of colored communities in the final graph")

    else:
        singular_playlist, public_playlist_count, changes = makePlaylistFromUser(user_id, True, allow_spotify)
        create_genres("ModularityClassData.csv", colored_communities)
        makeStatistics("ModularityClassData.csv", singular_playlist, public_playlist_count, colored_communities)



def apple_music_workflow(playlist_ids = None, colored_communities:int = 8888):
    global data
    if playlist_ids is None:
        print("Update the Apple Music Playlist Ids to contain playlists")
    
    elif not os.path.exists('ModularityClassData.csv'):
        if isinstance(playlist_ids, str):
            playlist_ids = [playlist_ids]
        
        public_playlist_count = len(playlist_ids)
        
        data = artistInfo(artistCountsFromPlaylist(playlist_ids, "Apple Music"), 20)
        saveJson()
        makeEdges(data,"edges20")
        makeNodes(data,"nodes20")

    elif colored_communities == 8888:
        print("Update the number of colored communities in the final graph")

    else:
        create_genres("ModularityClassData.csv", colored_communities)
        print("Make sure to make the statistics on your own")





# Either Apple Music, Spotify, or YouTube Music
service = "Spotify"


if service == "Spotify":
    # FOR SPOTIFY
    user_id = "XXXX"
    colored_communities = 8888
    allow_spotify = False
    spotify_workflow(user_id, colored_communities, allow_spotify)



elif service == "Apple Music":
    # FOR APPLE MUSIC
    playlist_ids = None
    colored_communities = 8888
    apple_music_workflow(playlist_ids, colored_communities)