from tkinter import *

import pygame
from tinytag import TinyTag
import io
from mutagen.id3 import ID3, APIC
from mutagen.mp3 import MP3
from PIL import Image, ImageTk

def get_album_cover(file_path):
    # Load the MP3 file and its ID3 tags
    audio = MP3(file_path, ID3=ID3)
    album_cover = None

    # Iterate over the tags to find the album cover (APIC frame)
    for tag in audio.tags.values():
        if isinstance(tag, APIC):
            album_cover = tag.data
            break

    if album_cover:
        # Convert the album cover data to an image
        image_data = io.BytesIO(album_cover)
        image = Image.open(image_data)
        return image
    else:
        print("No album cover found in the metadata")
        return None

def display_image(image, parent_frame):
    # Get frame dimensions
    frame_width = parent_frame.winfo_width()
    frame_height = parent_frame.winfo_height()
    
    # Resize the image to fit the frame
    resized_image = image.resize((frame_width, frame_height), Image.LANCZOS)
    
    # Convert the PIL image to a Tkinter-compatible image
    img = ImageTk.PhotoImage(resized_image)
    
    # Create a label to display the image
    img_label = Label(parent_frame, image=img)
    img_label.image = img  # Keep a reference to avoid garbage collection
    img_label.pack()

def play():
    pygame.mixer.music.load("Kaathalae Kaathalae - From _96_.mp3")
    pygame.mixer.music.play(loops=0)

def stop():
    pygame.mixer.music.stop()

pygame.mixer.init()  # Initializing pygame sound mixer

# Creating root window
root = Tk()
root.title("Music Player")  # Title of the window
root.geometry("1920x1080")  # Window size

# Creating play button
play_button = Button(root, text="Play The song ▶", command=play, font=("Monotype Corsiva", 32), justify="center")
play_button.place(x=200, y=100)

# Creating stop button
stop_button = Button(root, text="Stop ⏸️", command=stop)
stop_button.place(x=320, y=220)

# Creating a frame for the album cover
album_cover_frame = Frame(root, width=500, height=500, bg="white")
album_cover_frame.place(x=650, y=100)

# Update frame dimensions and display the image after the window has been rendered
def update_frame():
    image = get_album_cover('Kaathalae Kaathalae - From _96_.mp3')
    if image:
        display_image(image, album_cover_frame)

# Getting metadata of the song
audio = TinyTag.get("Kaathalae Kaathalae - From _96_.mp3")

# Creating a label for title and artist
title = StringVar()
title.set("Title: " + (audio.title if audio.title else "Unknown"))
title_label = Label(root, textvariable=title, justify="center", font=("Helvetica", 16))
title_label.place(x=180, y=300)

artist = StringVar()
artist.set("Artist: " + (audio.artist if audio.artist else "Unknown"))
artist_label = Label(root, textvariable=artist, justify="center", font=("Helvetica", 16))
artist_label.place(x=180, y=350)

# Wait until the frame is rendered to display the image
root.after(100, update_frame)

root.mainloop()
