import { useState, useEffect } from 'react'
import './AirSynth.css'

// We run this frontend from port 5173 using Vite, which is separate from the backend which is ran on port 8000

function App() {
  // Define states
  const [recording, setRecording] = useState(false) // states to hold recording info; initially not recording (false)
  const [currentNote1, setCurrentNote1] = useState("");
  const [currentNote2, setCurrentNote2] = useState("");

  // Define functions to update states
  const toggleRecording = async () => {
    if (!recording) {
      await fetch("http://localhost:8000/record/start", { method: "POST", });
    }
    else {
      await fetch("http://localhost:8000/record/stop", { method: "POST", });
    }
    setRecording(!recording); // Either way, toggle the current state
  };

  const playRecording = async () => {
    await fetch("http://localhost:8000/record/play", { method: "POST", });
  }

  // useEffect to display the current note continuously while the component mounts
  useEffect(() => {
    const freqToNote: Record<number, string> = { // map from key value -> note
      0: "C",
      1: "C#",
      2: "D",
      3: "D#",
      4: "E",
      5: "F",
      6: "F#",
      7: "G",
      8: "G#",
      9: "A",
      10: "A#",
      11: "B",
      12: "C",
    };

    // Tells the browser to run this function repeatedly every X milliseconds
    const interval = setInterval(async () => {
      const res = await fetch("http://localhost:8000/current_note");
      const { note1, note2 } = await res.json(); // note is the frequency from FastAPI
      setCurrentNote1(freqToNote[note1] ?? ""); // if note was none, return "", otherwise return the note mapping
      setCurrentNote2(freqToNote[note2] ?? "");
    }, 50); // 20 times/sec

    // Cleanup code for when React removes the component (i.e. we close the app)
    return () => clearInterval(interval);
  }, []);   // empty dep. array = only run once on mount

  return (
    <div className="synth-container">
      <h1>AirSynth</h1>
      
      <span className="current-note-left">{currentNote1}</span> {/* note 1 */}

      {/* Live video player inside this image tag! It listens to port 8000 which also needs to be running */}
      <div className="camera-feed">
         
        <img 
            src="http://localhost:8000/video_feed" 
            alt="Camera Stream" 
            width="640" 
            height="480"
        />

      </div>

      <span className="current-note-right">{currentNote2}</span> {/* note 2 */}
      
      <div className="controls">
        {/* Record button */}
        <button className="recordButton" onClick={toggleRecording} >  
          {recording ? "■ Stop Recording" : "● Record Audio"}
        </button>

        {/* Play button */}
        <button className="playRecordingButton" onClick={playRecording}>  
          Play Recording 🕪
        </button>
      </div>

    </div>
  );
}

export default App
