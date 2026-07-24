import numpy as np
import cv2
import os 
from dotenv import load_dotenv
import sounddevice as sd
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import time
import math
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi import Body, HTTPException
import uvicorn
from sqlalchemy import create_engine
from sqlalchemy import text
from auth import hash_password, verify_password
from songPresets import hot_cross_buns, mary_had_a_little_lamb, ode_to_joy, amazing_grace, when_the_saints_go_marching_in, yankee_doodle
import threading


# ---------- PostgreSQL database connection/logic & threading logic ----------
load_dotenv() # look for and load my .env file
posgreSQL_password = os.getenv("POSTGRESQL_PASSWORD") # grab password
engine = create_engine("postgresql+psycopg2://postgres:" + posgreSQL_password + "@localhost:5432/airsynth") # initialize db engine

with engine.connect() as conn: # test connection to db
    print("Connected to PostgreSQL database!")

# This incrementor function will be ran in a background thread as to not slow down main camera loop latency with database queries
def update_play_time():
    while True:
        time.sleep(60) # wait a minute

        if current_user_id is not None: # Only if we're logged in at this point...
            with engine.begin() as conn: # update database for future frontend call/access; if we got here, we know we're signed in so use user_id
                conn.execute(
                    text("""
                        UPDATE users
                        SET total_minutes_played = total_minutes_played + 1
                        WHERE id = :id
                    """),
                    {"id": current_user_id}
                )

# Start the background thread for updating timed played into the database; a daemon thread is a background thread that auto shuts down as soon as the main (non-daemon) program finishes executing
threading.Thread(target=update_play_time, daemon=True).start()


# ---------- FastAPI creation ----------
app = FastAPI(title="Backend Server")
app.add_middleware( # Allow each frontend to talk to this Python backend
    CORSMiddleware,
    allow_origins=["*"], # In production, we'd restrict this to localhost:5173
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Core CV & audio engine/logic ----------
# Song globals
is_playing = False # whether or not user has requested song
current_circ_x = None # circle's current pos on the screen
current_circ_y = None
hand1_in_zone = False # anti-spam locks; true when a hand enters the circle and stops a second hit until the hand moves back out (false)
hand2_in_zone = False
song_idx = 0 # keep track of current place
radius = 25 # how large our circles are
active_song = mary_had_a_little_lamb()

# Synthesizer class
class SimpleSynth:
    def __init__(self):
        self.sample_rate = 44100
        self.amp_ramp = 0.002  # bigger ramp = faster fade

        self.phase1 = 0 # We track phase as a raw angle (0 to 2*PI) instead of frame counts
        self.target_freq1 = 261.63 # Using curr and target amps for an 'envelope' to fade the sounds in
        self.current_freq1 = 261.63
        self.target_amp1 = 0
        self.current_amp1 = 0

        # Adding a second frequency only changes one thing; we still calc it's wave but before sending it
        # to the speakers, we just add the two waveforms together
        self.phase2 = 0 
        self.target_freq2 = 261.63 
        self.current_freq2 = 261.63
        self.target_amp2 = 0
        self.current_amp2 = 0

        self.stream = sd.OutputStream(
            channels=1,
            callback=self.audio_callback,
            samplerate=self.sample_rate
        )

        # Members to track whether or not we're recording, and if we are, storing the audio 
        self.recording = False
        self.recorded_chunks = []
        self.stream.start()

        # To track normalized volumes for the frontend
        self.vol1 = 0
        self.vol2 = 0

    # Audio callback function is what it uses to call itself over and over
    def audio_callback(self, outdata, frames, time_info, status): 
        # Frequency 1 calculation
        # Calculate the targets for the end of this specific block; slowly adjusts towards the target
        next_freq1 = 0.9 * self.current_freq1 + 0.1 * self.target_freq1

        next_amp1 = self.current_amp1
        if self.current_amp1 < self.target_amp1:
            next_amp1 = min(self.current_amp1 + self.amp_ramp * frames, self.target_amp1)
        elif self.current_amp1 > self.target_amp1:
            next_amp1 = max(self.current_amp1 - self.amp_ramp * frames, self.target_amp1)

        # This code ensures a perfectly smooth glide between frames.
        # Interpolation:
        # Instead of 1 flat number, create an array of values that smoothly glide 
        # from the current state to the next state over the length of the buffer.
        freqs1 = np.linspace(self.current_freq1, next_freq1, frames, endpoint=False)
        amps1 = np.linspace(self.current_amp1, next_amp1, frames, endpoint=False)

        # Continuous phase accumulation:
        # Calculate exactly how much the angle changes per sample, then cumulatively add it
        phase_increments1 = 2 * np.pi * freqs1 / self.sample_rate # Finding Delta theta 
        phases1 = self.phase1 + np.cumsum(phase_increments1)
        
        # Generate the perfectly smooth waveform
        # First stack the overtones (harmonics)
        base_wave1 = np.sin(phases1)               # Fundamental note (loudest)
        base_wave1 += 0.5 * np.sin(phases1 * 2)    # 1st Overtone (Octave up, half volume)
        base_wave1 += 0.25 * np.sin(phases1 * 3)   # 2nd Overtone (Octave + 5th, quarter vol)
        base_wave1 += 0.125 * np.sin(phases1 * 4)  # 3rd Overtone (Two octaves up)

        # Normalize and apply volume. We divide by 1.875 (which is 1 + 0.5 + 0.25 + 0.125) so the added waves 
        # don't push the volume past 1.0 and cause speaker clipping after we mult by amps.
        wave1 = amps1 * (base_wave1 / 1.875)

        # (Optional) frequency 2 wave calculation
        next_freq2 = 0.9 * self.current_freq2 + 0.1 * self.target_freq2

        next_amp2 = self.current_amp2
        if self.current_amp2 < self.target_amp2:
            next_amp2 = min(self.current_amp2 + self.amp_ramp * frames, self.target_amp2)
        elif self.current_amp2 > self.target_amp2:
            next_amp2 = max(self.current_amp2 - self.amp_ramp * frames, self.target_amp2)

        freqs2 = np.linspace(self.current_freq2, next_freq2, frames, endpoint=False)
        amps2 = np.linspace(self.current_amp2, next_amp2, frames, endpoint=False)

        phase_increments2 = 2 * np.pi * freqs2 / self.sample_rate
        phases2 = self.phase2 + np.cumsum(phase_increments2)
        
        base_wave2 = np.sin(phases2)              
        base_wave2 += 0.5 * np.sin(phases2 * 2)    
        base_wave2+= 0.25 * np.sin(phases2 * 3)   
        base_wave2 += 0.125 * np.sin(phases2 * 4)  

        # Normalize and apply volume. We divide by 1.875 (which is 1 + 0.5 + 0.25 + 0.125) so the added waves 
        # don't push the volume past 1.0 and cause speaker clipping after we mult by amps.
        wave2 = amps2 * (base_wave2 / 1.875)

        # Save state(s) for the next callback
        # Use modulo 2*PI so the float doesn't eventually overflow after playing for 3 hours
        self.phase1 = phases1[-1] % (2 * np.pi) 
        self.current_freq1 = next_freq1
        self.current_amp1 = next_amp1
        self.phase2 = phases2[-1] % (2 * np.pi) 
        self.current_freq2 = next_freq2
        self.current_amp2 = next_amp2

        # Calculate the combined wave by adding the two independent waves together
        mixed_wave = wave1 + wave2
        
        # If we're recording, add the wave to our array of chunks; use a shallow copy
        if self.recording:
            self.recorded_chunks.append(mixed_wave.copy())

        # Send the new wave to outdata in a column of data; the -1 tells Numpy to calculate the exact number of rows needed based on the data's length
        outdata[:] = mixed_wave.reshape(-1, 1)

    def start_recording(self):
        self.recorded_chunks = [] # Clear recorded data
        self.recording = True

    def stop_recording(self):
        self.recording = False # Update status

        # Return the output of the recording session; concatenate the chunks into a continuous array for use in playback
        return None if len(self.recorded_chunks) == 0 else np.concatenate(self.recorded_chunks) 

    def stop(self):
        self.stream.stop()
        self.stream.close()

def handIsClosed(hand):
    # Check if a hand is closed
    palm_width = math.dist( # Using values between 0 and 1 to calc dist
        (hand[5].x, hand[5].y),    # index MCP
        (hand[17].x, hand[17].y)   # pinky MCP
    )
    thumb_pinky = math.dist(
        (hand[4].x, hand[4].y),    # thumb tip
        (hand[20].x, hand[20].y)   # pinky tip
    )

    # Normalize based on how wide our palm is in the camera
    ratio = thumb_pinky / palm_width

    # print(ratio)
    if ratio < 1.33:
        return True, ratio
    else:
        return False, ratio

# Start-up:
# Instantiate the class
synth = SimpleSynth()

# Camera class to run on a backround thread, reduces generation loop latency
class ThreadedCamera:
    def __init__(self, src=0):
        self.capture = cv2.VideoCapture(src)
        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.capture.set(cv2.CAP_PROP_FPS, 30)
        self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        # Read the very first frame to initialize
        self.status, self.frame = self.capture.read()
        self.stopped = False

    def start(self):
        # Daemon=True ensures the thread dies automatically when your server stops
        t = threading.Thread(target=self.update, args=(), daemon=True)
        t.start()
        return self

    def update(self):
        # This loop runs in the background, constantly refreshing self.frame
        while not self.stopped:
            if self.capture.isOpened():
                self.status, self.frame = self.capture.read()
            if not self.status:
                self.stop()

    def read(self):
        # Return the most recent frame instantly from memory
        return self.status, self.frame

    def stop(self):
        self.stopped = True
        if self.capture.isOpened():
            self.capture.release()

recorded_audio = None # Initialize array globally to store any recorded audio
curr_key1 = None # Initialize what notes we're playing globally so we can update in the video generation and send to the frontend
curr_key2 = None
missed_frames = 0 # Because of frame flickering, we count up how many frames were missed so we don't send false negatives to the frontend
current_user_id = None
camera_active = False # for handling the camera being on/off between logins/logouts

notes = [ # Array of notes to play
    261.63,  # C4
    277.18,  # C#4/Db4
    293.66,  # D4
    311.13,  # D#4/Eb4
    329.63,  # E4
    349.23,  # F4
    369.99,  # F#4/Gb4
    392.00,  # G4
    415.30,  # G#4/Ab4
    440.00,  # A4
    466.16,  # A#4/Bb4
    493.88,  # B4
    523.25   # C5
]

key_width = 640 // 13 # Each key is 80 pixels wide on the screen, filling up entire screen

print("Starting air piano... (Press 'q' or Esc to quit)")

# Setting up MediaPipe hand tracking
base_options = python.BaseOptions(
    model_asset_path="hand_landmarker.task"
)

options = vision.HandLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    min_hand_detection_confidence=0.38, # Confidence threshold - affects how sensitive it is to picking up your hands
    min_hand_presence_confidence=0.38,
    min_tracking_confidence=0.25,
    num_hands=2 # Starting with 1 hand for simplicity; eventually add both hands and superposition to this
)

detector = vision.HandLandmarker.create_from_options(options)

# This is the generator funciton that our StreamingResponse uses to yield over data frames from the camera
def generate_frames():
    global curr_key1, curr_key2, missed_frames, camera_active, current_user_id # need to specify to update/use the global vars so the other endpoints can access these and not just local vars
    global song_idx, is_playing, current_circ_x, current_circ_y, hand1_in_zone, hand2_in_zone, active_song, radius

    # Give the previous session a split-second to release the camera hardware
    time.sleep(0.5)

    # Setting up webcam only when the user requests a feed
    cap = ThreadedCamera(0).start()

    try:
        while camera_active: # only while we have the go ahead signal from the frontend - this should be true whenever we run this func bc we'll be logged in already
            hand1 = None
            hand2 = None
        
            # Grab the depth and color frames from the cam
            ret, color_image = cap.read()

            if not ret:
                # Break the loop instead of continuing. 
                # 'continue' causes a 100% CPU lock when the camera disconnects!
                print("Camera frame dropped. Exiting stream.")
                break

            # Mirror the image so it mirrors the user's hands
            color_image = cv2.flip(color_image, 1)

            # flip the colors so MediaPipe can 'see' properly, needs RGB not BGR
            rgb_image = cv2.cvtColor(color_image, cv2.COLOR_BGR2RGB)

            # Format the image to be a mediapipe image so that the hand detector works properly
            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb_image
            )

            timestamp_ms = int(time.time() * 1000)

            # Capture result of hand detection
            result = detector.detect_for_video(mp_image, timestamp_ms)

            # If we detected hands, move onto the audio logic based on the landmarkers
            if result.hand_landmarks:
                missed_frames = 0 # We detected hands, so we reset how many we've missed now

                # Calculate which key to play based on location of hand
                hand1 = result.hand_landmarks[0]
                hand2 = None 
                if len(result.hand_landmarks) > 1: # If we detected a second hand, use it
                    hand2 = result.hand_landmarks[1]
                
                # First hand
                middle_fing_x_pixel1 = int(hand1[9].x * 640) # Base of middle finger 
                middle_fing_y_pixel1 = int(hand1[9].y * 480)
                curr_key1 = middle_fing_x_pixel1 // key_width # Integer round to the nearest note

                # Check if the 1st hand is closed based on pinky to thumb distance as a ratio to palm width 
                # We need to use the ratio because the hand could be any depth from the camera
                hand1_closed, ratio1 = handIsClosed(hand1)
                ratio1 /= 3.1 # Normalize based on it's max realistic val
                ratio1 = min(ratio1, 1) # Ceiling of 1

                # ADD HAND TILT THAT INTRODUCES VIBRATO/DIFFERENT SOUND???

                # Second hand, if it exists
                if hand2 is not None:
                    middle_fing_x_pixel2 = int(hand2[9].x * 640) # Base of middle finger 
                    middle_fing_y_pixel2 = int(hand2[9].y * 480)
                    curr_key2 = middle_fing_x_pixel2 // key_width # Integer round to the nearest note

                    hand2_closed, ratio2 = handIsClosed(hand2)
                    ratio2 /= 3.1
                    ratio2 = min(ratio2, 1)
                
                    # If we're in this block, we know there's a 2nd hand active, so set it's freq/amp
                    if (0 <= curr_key2 < 13) and (hand2_closed == False):
                        synth.target_freq2 = notes[curr_key2] 
                        synth.target_amp2 = 0.5 * ratio2 * (1.0 - hand2[9].y)
                        synth.vol2 = 2 * synth.target_amp2 # since ratio is 0-1 and hand.y is 0-1, 0.5 * 2 = 1
                    elif hand2_closed == True:
                        synth.target_amp2 = 0.0
                        synth.vol2 = 0.0

                else: # If we didn't detect 2nd hand, mute it
                    synth.target_amp2 = 0.0
                    synth.vol2 = 0.0

                # Potentially add depth rules to this later, but it's causing choppy audio currently
                # keys should be between idx 0 and 13
                if (0 <= curr_key1 < 13) and (hand1_closed == False):
                    synth.target_freq1 = notes[curr_key1]
                    synth.target_amp1 = 0.5 * ratio1 * (1.0 - hand1[9].y) # Volume is a function of how closed your hand is, and how high up it is
                    synth.vol1 = 2 * synth.target_amp1
                elif hand1_closed == True:
                    synth.target_amp1 = 0.0
                    synth.vol1 = 0.0
                
                # Draw the landmarks on screen for a visual 
                for hand in result.hand_landmarks:
                    for landmark in hand:

                        x = int(landmark.x * 640)
                        y = int(landmark.y * 480)

                        cv2.circle(
                            color_image,
                            (x, y),
                            3,
                            (0, 255, 0),
                            -1
                        )

            else: # Otherwise no hands were detected, keep it on mute
                missed_frames += 1 # Incremement how many frames have come back as no hands
                if missed_frames >= 3: # If it's been 3 or more, we can be more sure that we really aren't playing, and not just random noise flickering
                    curr_key1 = None
                    curr_key2 = None

                synth.target_amp1 = 0.0
                synth.target_amp2 = 0.0

            # If the user has actively requested a song and is not at the end
            if is_playing and song_idx < len(active_song):
                # Requirement: active_song is a list of tuples like [(100, 200), (300, 400)]
                target_x = active_song[song_idx][0]
                target_y = active_song[song_idx][1]
                
                # Linear interpolation to make it a glide to next target rather than an instant jump
                if current_circ_x is None:
                    current_circ_x = target_x
                    current_circ_y = target_y
                else:
                    # Move % of the way to the target each frame for a smooth glide; if we haven't hit, this is just 0 * X so it doesn't move
                    current_circ_x += (target_x - current_circ_x) * 0.2
                    current_circ_y += (target_y - current_circ_y) * 0.2
                
                circ_x_int = int(current_circ_x)
                circ_y_int = int(current_circ_y)
                
                # Draw circle
                cv2.circle(color_image, (circ_x_int, circ_y_int), radius, (255, 120, 100), 2, cv2.LINE_AA)
                cv2.circle(color_image, (circ_x_int, circ_y_int), radius - 6, (255, 50, 50), 3, cv2.LINE_AA)
                cv2.circle(color_image, (circ_x_int, circ_y_int), 5, (255, 255, 255), -1, cv2.LINE_AA)
                
                hit = False
                
                # Now deal with both hands and hit logic
                # Hand 1 check:
                if hand1 is not None: # if it's detected
                    hx1 = int(hand1[9].x * 640)
                    hy1 = int(hand1[9].y * 480)
                    dist1 = math.hypot(hx1 - circ_x_int, hy1 - circ_y_int) # calc how far we are from the circle
                    
                    if dist1 < radius:
                        if not hand1_in_zone:  # Must have been outside to trigger a hit
                            hit = True
                        hand1_in_zone = True
                    else:
                        hand1_in_zone = False
                else:
                    hand1_in_zone = False

                # Hand 2 check:
                if hand2 is not None:
                    hx2 = int(hand2[9].x * 640)
                    hy2 = int(hand2[9].y * 480)
                    dist2 = math.hypot(hx2 - circ_x_int, hy2 - circ_y_int)
                    
                    if dist2 < radius:
                        if not hand2_in_zone:  
                            hit = True
                        hand2_in_zone = True
                    else:
                        hand2_in_zone = False
                else:
                    hand2_in_zone = False
                
                # Advance the song if we had a hit on the note
                if hit:
                    # Draw a brief flash (thicker green circle) to show it was hit
                    cv2.circle(color_image, (circ_x_int, circ_y_int), radius, (50, 255, 120), -1, cv2.LINE_AA)
                    song_idx += 1
                    
                    # Stop the song if we reached the end
                    if song_idx >= len(active_song):
                        is_playing = False
                        current_circ_x = None
            
            # Now that all the camera/hand logic is done, we can send it to the web server
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 70] # compress size to reduce latency
            ret, buffer = cv2.imencode('.jpg', color_image, encode_param) # Compress frame to JPG
            if not ret:
                continue

            # Conv to bytes so it can travel over the network
            frame_bytes = buffer.tobytes()

            # Yield hands over the current chunk of data to FastAPI, then keeps running
            yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

    finally: # Does the same functionality as the logout endpoint
        # This executes the moment of a logout or when the user closes the tab
        cap.stop()
        camera_active = False # not required but good practice since it should already be set
        current_user_id = None # make sure this is None so that no users are getting extra playtime

        # To be safe, reset audio values too
        curr_key1 = None
        curr_key2 = None
        synth.target_amp1 = 0
        synth.target_amp2 = 0
        synth.vol1 = 0
        synth.vol2 = 0

        print("logging out")


# ---------- REST architecture/requests that can be called via frontend: routing backend data to our web server ----------  
@app.on_event("shutdown")
def shutdown_event():
    # Finishing up 
    synth.stop() 
    cv2.destroyAllWindows()

    print("Camera and audio stopped safely.")
        
@app.get("/video_feed") # GET endpoint to fetch camera data and/or user data
def video_feed(): # Streams the generator to our frontend
    return StreamingResponse(
        generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@app.get("/current_stats")
def get_stats():
    return { "note1": curr_key1, "note2": curr_key2, "volume1": synth.vol1, "volume2": synth.vol2 }

@app.get("/user_stats")
def user_stats():
    # This would only be called from a logged-into page, so we'd always have a database to query 

    with engine.connect() as conn: # simply fetch the stat from the database, which is being constantly updated
        result = conn.execute(
            text("""
                 SELECT total_minutes_played
                 FROM users
                 WHERE id = :i
            """),
            {"i": current_user_id}
        ).fetchone()

    # Should always return a proper integer value because we should always be logged in when it's useEffect is called
    total_mins_played = result.total_minutes_played

    return { # return this to the frontend for displaying
        "total_minutes_played": total_mins_played
    }

# Defining POST endpoints so that the user can modify the backend server to record/play audio
@app.post("/record/start")
def start_record():
    synth.start_recording() # Call synth start_recording function
    return {"status": "recording"}

@app.post("/record/stop")
def stop_record():
    global recorded_audio

    recorded_audio = synth.stop_recording() # Call synth class function, storing audio buffer
    return {"status": "stopped"}

@app.post("/record/play")
def play_recording():
    if recorded_audio is not None:
        sd.play(recorded_audio, synth.sample_rate) # Play the audio clip over whatever is currently also being played - nonblocking

    return {"status": "playing"}

@app.post('/start_song')
def start_song(): # for when user selects button to play a song
    global is_playing, song_idx, current_circ_x, current_circ_y
    global hand1_in_zone, hand2_in_zone
    
    is_playing = True
    song_idx = 0
    current_circ_x = None # Reset so the first note doesn't glide from nowhere
    current_circ_y = None
    hand1_in_zone = False
    hand2_in_zone = False
    
    return {"status": "started"}, 200

@app.post("/register")
def register(data: dict = Body(...)): # Body tells FastAPI to read the data from the JSON body of a POST request; takes in a dict of user: xxx, password: xxx
    username = data["username"] # read the username from the data map
    password = hash_password(data["password"]) # hash the password that we read from data before we store it into our table

    # 'text' wraps a raw SQL string inside a TextClause object so SQLAlchemy can execute it as a secure, structured database statement
    with engine.begin() as conn: # connect to db to insert username/pass entry
        conn.execute(text(""" 
                INSERT INTO users (username, password_hash)
                VALUES (:u, :p)
            """),
            {"u": username, "p": password}
        )

    return {"status": "registered"}

@app.post("/login")
def login(data: dict = Body(...)):
    global current_user_id, camera_active # Storing ID for later, and giving generate_frames the go ahead for cam

    username = data["username"] # grab username and password from JSON body provided
    password = data["password"]

    with engine.connect() as conn: # try to fetch the id and password based on their username
        result = conn.execute(
            text("""
                SELECT id, password_hash
                FROM users
                WHERE username = :u
            """),
            {"u": username}
        ).fetchone()

    if result is None: # if we couldn't find an entry, the username wasn't associated with the users table
        raise HTTPException(status_code=401, detail="Invalid username or password") # exception returns structured json error response that we can provide to user

    if not verify_password(password, result.password_hash): # if we can't verify the password, throw an error
        raise HTTPException(status_code=401, detail="Invalid username or password")
    
    current_user_id = result.id # if we got here, it was a sucess so set the ID
    camera_active = True # set signal to be true, time to run the camera/cv function

    # Return success and the user's id and username
    return {
        "status": "success",
        "user_id": result.id,
        "username": username
    }

@app.post("/logout")
def logout():
    global current_user_id, camera_active, curr_key1, curr_key2 # grab user id from what was set globally before

    current_user_id = None # reset it to None
    camera_active = False # turn off the camera, wait for next person to log in

    # Reset synth values
    curr_key1 = None
    curr_key2 = None
    synth.target_amp1 = 0
    synth.target_amp2 = 0
    synth.vol1 = 0
    synth.vol2 = 0

    return {"status": "logged out"}

# ---------- Main ----------  
if __name__ == "__main__":
    print("Starting AirSynth")
    uvicorn.run(app, host="0.0.0.0", port=8000) # Running the server using uvicorn port 8000
