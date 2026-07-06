// import { useState } from 'react'
import './AirSynth.css'

function App() {
  // const [count, setCount] = useState(0)

  return (
    <div className="synth-container">
      <h1>AirSynth Dashboard</h1>
      
      {/* Live video player inside this image tag! */}
      <div className="camera-feed">
        <img 
            src="http://localhost:8000/video_feed" 
            alt="RealSense Camera Stream" 
            width="640" 
            height="480"
        />
      </div>

    </div>
  )
}

export default App
