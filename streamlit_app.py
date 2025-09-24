import streamlit as st
import cv2
import numpy as np
import face_recognition
from deepface import DeepFace
import pickle
import os
from PIL import Image
import time
from streamlit_webrtc import webrtc_streamer, VideoTransformerBase, RTCConfiguration
import av

# Page configuration
st.set_page_config(
    page_title="Face Recognition & Emotion Detection",
    page_icon="😊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .feature-box {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 10px;
        margin: 1rem 0;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
    .error-box {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        color: #721c24;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

class FaceRecognitionProcessor:
    def __init__(self):
        self.known_faces = []
        self.known_names = []
        self.faces_db_file = "known_faces.pkl"
        self.load_known_faces()
    
    def load_known_faces(self):
        """Load known faces from file"""
        if os.path.exists(self.faces_db_file):
            try:
                with open(self.faces_db_file, 'rb') as f:
                    data = pickle.load(f)
                    self.known_faces = data.get('faces', [])
                    self.known_names = data.get('names', [])
                return f"Loaded {len(self.known_faces)} known faces"
            except Exception as e:
                return f"Error loading known faces: {str(e)}"
        return "No existing face database found"
    
    def save_known_faces(self):
        """Save known faces to file"""
        try:
            data = {
                'faces': self.known_faces,
                'names': self.known_names
            }
            with open(self.faces_db_file, 'wb') as f:
                pickle.dump(data, f)
            return "Face database saved successfully"
        except Exception as e:
            return f"Error saving face database: {str(e)}"
    
    def add_face(self, image, name):
        """Add a new face to the database"""
        try:
            # Convert PIL image to numpy array
            if isinstance(image, Image.Image):
                image = np.array(image)
            
            # Convert BGR to RGB if needed
            if len(image.shape) == 3 and image.shape[2] == 3:
                image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Find face encodings
            face_encodings = face_recognition.face_encodings(image)
            
            if face_encodings:
                self.known_faces.append(face_encodings[0])
                self.known_names.append(name)
                save_result = self.save_known_faces()
                return f"Face for '{name}' added successfully! {save_result}"
            else:
                return "No face detected in the image. Please try again."
        except Exception as e:
            return f"Error adding face: {str(e)}"
    
    def recognize_face_and_emotion(self, image):
        """Recognize faces and detect emotions"""
        try:
            # Convert PIL image to numpy array
            if isinstance(image, Image.Image):
                image = np.array(image)
            
            # Convert BGR to RGB if needed
            if len(image.shape) == 3 and image.shape[2] == 3:
                image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Find faces
            face_locations = face_recognition.face_locations(image)
            face_encodings = face_recognition.face_encodings(image, face_locations)
            
            results = []
            
            for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                # Face recognition
                matches = face_recognition.compare_faces(self.known_faces, face_encoding)
                name = "Unknown"
                
                if True in matches:
                    first_match_index = matches.index(True)
                    name = self.known_names[first_match_index]
                
                # Emotion detection
                face_roi = image[top:bottom, left:right]
                emotion = "Unknown"
                
                try:
                    if face_roi.size > 0:
                        result = DeepFace.analyze(face_roi, actions=['emotion'], enforce_detection=False)
                        emotion = result[0]['dominant_emotion'].upper()
                except:
                    emotion = "Unknown"
                
                results.append({
                    'name': name,
                    'emotion': emotion,
                    'location': (top, right, bottom, left)
                })
            
            return results
        except Exception as e:
            return f"Error in recognition: {str(e)}"

class VideoTransformer(VideoTransformerBase):
    def __init__(self):
        self.processor = FaceRecognitionProcessor()
        self.mode = "recognize"  # or "detect"
    
    def recv(self, frame):
        img = frame.to_ndarray(format="bgr24")
        
        if self.mode == "recognize":
            # Convert to RGB for face_recognition
            rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            # Find faces
            face_locations = face_recognition.face_locations(rgb_img)
            face_encodings = face_recognition.face_encodings(rgb_img, face_locations)
            
            for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                # Face recognition
                matches = face_recognition.compare_faces(self.processor.known_faces, face_encoding)
                name = "Unknown"
                
                if True in matches:
                    first_match_index = matches.index(True)
                    name = self.processor.known_names[first_match_index]
                
                # Emotion detection
                face_roi = rgb_img[top:bottom, left:right]
                emotion = "Unknown"
                
                try:
                    if face_roi.size > 0:
                        result = DeepFace.analyze(face_roi, actions=['emotion'], enforce_detection=False)
                        emotion = result[0]['dominant_emotion'].upper()
                except:
                    emotion = "Unknown"
                
                # Draw rectangle and labels
                cv2.rectangle(img, (left, top), (right, bottom), (0, 0, 255), 2)
                
                # Display name and emotion
                label = f"{name} - {emotion}"
                cv2.putText(img, label, (left, top - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        
        else:  # detect mode
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            
            for (x, y, w, h) in faces:
                cv2.rectangle(img, (x, y), (x + w, y + h), (255, 0, 0), 2)
                cv2.putText(img, "Face Detected", (x, y - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 0, 0), 2)
        
        return av.VideoFrame.from_ndarray(img, format="bgr24")

# Initialize the processor
if 'processor' not in st.session_state:
    st.session_state.processor = FaceRecognitionProcessor()

def main():
    # Header
    st.markdown('<h1 class="main-header">😊 Face Recognition & Emotion Detection</h1>', unsafe_allow_html=True)
    
    # Sidebar
    st.sidebar.title("🎯 Controls")
    
    # Load status
    load_status = st.session_state.processor.load_known_faces()
    st.sidebar.info(load_status)
    
    # Main functionality selection
    tab1, tab2, tab3, tab4 = st.tabs(["📹 Live Recognition", "👤 Store Face", "📋 Known Faces", "📸 Test Image"])
    
    with tab1:
        st.markdown('<div class="feature-box">', unsafe_allow_html=True)
        st.subheader("🔴 Live Face Recognition & Emotion Detection")
        st.write("This will show live camera feed with real-time face recognition and emotion detection.")
        
        # WebRTC configuration
        RTC_CONFIGURATION = RTCConfiguration({
            "iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]
        })
        
        webrtc_ctx = webrtc_streamer(
            key="face-recognition",
            video_transformer_factory=VideoTransformer,
            rtc_configuration=RTC_CONFIGURATION,
            media_stream_constraints={"video": True, "audio": False},
        )
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    with tab2:
        st.markdown('<div class="feature-box">', unsafe_allow_html=True)
        st.subheader("👤 Store a New Face")
        st.write("Upload an image or take a photo to store a new face in the database.")
        
        # Name input
        name = st.text_input("Enter person's name:", placeholder="e.g., John Doe")
        
        # Image upload
        uploaded_file = st.file_uploader("Choose an image file", type=['jpg', 'jpeg', 'png'])
        
        # Camera input
        camera_image = st.camera_input("Or take a photo")
        
        if st.button("💾 Store Face", type="primary"):
            if not name:
                st.error("Please enter a name first!")
            elif not uploaded_file and not camera_image:
                st.error("Please upload an image or take a photo!")
            else:
                image = None
                if uploaded_file:
                    image = Image.open(uploaded_file)
                elif camera_image:
                    image = Image.open(camera_image)
                
                if image:
                    with st.spinner("Processing image..."):
                        result = st.session_state.processor.add_face(image, name)
                    
                    if "successfully" in result:
                        st.markdown(f'<div class="success-box">{result}</div>', unsafe_allow_html=True)
                        st.balloons()
                    else:
                        st.markdown(f'<div class="error-box">{result}</div>', unsafe_allow_html=True)
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    with tab3:
        st.markdown('<div class="feature-box">', unsafe_allow_html=True)
        st.subheader("📋 Known Faces Database")
        
        if st.session_state.processor.known_names:
            st.success(f"Total stored faces: {len(st.session_state.processor.known_names)}")
            
            # Display in columns
            cols = st.columns(3)
            for i, name in enumerate(st.session_state.processor.known_names):
                with cols[i % 3]:
                    st.markdown(f"**{i+1}.** {name}")
            
            # Option to clear database
            if st.button("🗑️ Clear All Faces", type="secondary"):
                if st.session_state.get('confirm_clear', False):
                    st.session_state.processor.known_faces = []
                    st.session_state.processor.known_names = []
                    st.session_state.processor.save_known_faces()
                    st.success("All faces cleared!")
                    st.session_state.confirm_clear = False
                    st.rerun()
                else:
                    st.session_state.confirm_clear = True
                    st.warning("Click again to confirm clearing all faces!")
        else:
            st.info("No faces stored yet. Use the 'Store Face' tab to add faces.")
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    with tab4:
        st.markdown('<div class="feature-box">', unsafe_allow_html=True)
        st.subheader("📸 Test Face Recognition on Image")
        st.write("Upload an image to test face recognition and emotion detection.")
        
        test_file = st.file_uploader("Choose a test image", type=['jpg', 'jpeg', 'png'], key="test")
        
        if test_file:
            test_image = Image.open(test_file)
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("Original Image")
                st.image(test_image, use_column_width=True)
            
            with col2:
                st.subheader("Recognition Results")
                
                with st.spinner("Analyzing image..."):
                    results = st.session_state.processor.recognize_face_and_emotion(test_image)
                
                if isinstance(results, list) and results:
                    for i, result in enumerate(results):
                        st.markdown(f"""
                        **Face {i+1}:**
                        - **Name:** {result['name']}
                        - **Emotion:** {result['emotion']}
                        """)
                elif isinstance(results, list):
                    st.info("No faces detected in the image.")
                else:
                    st.error(results)
        
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Footer
    st.markdown("---")
    st.markdown("Built with ❤️ using Streamlit, OpenCV, DeepFace, and face_recognition")

if __name__ == "__main__":
    main()
