import cv2
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from PIL import Image, ImageTk
import face_recognition
import numpy as np
from deepface import DeepFace
import pickle
import os
from threading import Thread
import time

class FaceEmotionApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Face Recognition & Emotion Detection")
        self.root.geometry("800x600")
        
        # Initialize variables
        self.known_faces = []
        self.known_names = []
        self.faces_db_file = "known_faces.pkl"
        self.cap = None
        self.is_camera_running = False
        self.current_mode = None
        
        # Load face cascade
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        
        # Setup UI first
        self.setup_ui()
        
        # Load known faces after UI is ready
        self.load_known_faces()
    
    def setup_ui(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Title
        title_label = ttk.Label(main_frame, text="Face Recognition & Emotion Detection", 
                               font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # Buttons frame
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.grid(row=1, column=0, columnspan=3, pady=(0, 20))
        
        # Store Face button
        self.store_btn = ttk.Button(buttons_frame, text="Store a Face", 
                                   command=self.store_face_mode, width=20)
        self.store_btn.grid(row=0, column=0, padx=5)
        
        # Recognize Face button
        self.recognize_btn = ttk.Button(buttons_frame, text="Recognize Face & Emotion", 
                                       command=self.recognize_mode, width=25)
        self.recognize_btn.grid(row=0, column=1, padx=5)
        
        # List Known Faces button
        self.list_btn = ttk.Button(buttons_frame, text="List Known Faces", 
                                  command=self.list_known_faces, width=20)
        self.list_btn.grid(row=0, column=2, padx=5)
        
        # Video frame
        self.video_frame = ttk.LabelFrame(main_frame, text="Camera Feed", padding="5")
        self.video_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        # Video label
        self.video_label = ttk.Label(self.video_frame, text="Camera feed will appear here")
        self.video_label.grid(row=0, column=0)
        
        # Control buttons frame
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=3, column=0, columnspan=3, pady=10)
        
        # Start/Stop camera buttons
        self.start_btn = ttk.Button(control_frame, text="Start Camera", 
                                   command=self.start_camera, width=15)
        self.start_btn.grid(row=0, column=0, padx=5)
        
        self.stop_btn = ttk.Button(control_frame, text="Stop Camera", 
                                  command=self.stop_camera, width=15, state='disabled')
        self.stop_btn.grid(row=0, column=1, padx=5)
        
        # Status label
        self.status_label = ttk.Label(main_frame, text="Ready", foreground="green")
        self.status_label.grid(row=4, column=0, columnspan=3, pady=10)
        
        # Results frame
        self.results_frame = ttk.LabelFrame(main_frame, text="Results", padding="5")
        self.results_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Results text
        self.results_text = tk.Text(self.results_frame, height=6, width=70)
        self.results_text.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        # Scrollbar for results
        scrollbar = ttk.Scrollbar(self.results_frame, orient="vertical", command=self.results_text.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.results_text.configure(yscrollcommand=scrollbar.set)
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        self.results_frame.columnconfigure(0, weight=1)
    
    def load_known_faces(self):
        """Load known faces from file"""
        if os.path.exists(self.faces_db_file):
            try:
                with open(self.faces_db_file, 'rb') as f:
                    data = pickle.load(f)
                    self.known_faces = data.get('faces', [])
                    self.known_names = data.get('names', [])
                self.log_result(f"Loaded {len(self.known_faces)} known faces")
            except Exception as e:
                self.log_result(f"Error loading known faces: {str(e)}")
        else:
            self.log_result("No existing face database found")
    
    def save_known_faces(self):
        """Save known faces to file"""
        try:
            data = {
                'faces': self.known_faces,
                'names': self.known_names
            }
            with open(self.faces_db_file, 'wb') as f:
                pickle.dump(data, f)
            self.log_result("Face database saved successfully")
        except Exception as e:
            self.log_result(f"Error saving face database: {str(e)}")
    
    def log_result(self, message):
        """Add message to results text area"""
        timestamp = time.strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {message}\n"
        
        # Check if results_text exists (UI is ready)
        if hasattr(self, 'results_text'):
            self.results_text.insert(tk.END, formatted_message)
            self.results_text.see(tk.END)
            self.root.update_idletasks()
        else:
            # Print to console if UI not ready yet
            print(f"LOG: {formatted_message.strip()}")
    
    def store_face_mode(self):
        """Set mode to store face"""
        if not self.is_camera_running:
            messagebox.showwarning("Camera Not Running", "Please start the camera first")
            return
        
        name = simpledialog.askstring("Store Face", "Enter the person's name:")
        if name:
            self.current_mode = "store"
            self.store_name = name
            self.status_label.config(text=f"Mode: Store Face for '{name}' - Look at camera and press SPACE", 
                                   foreground="blue")
            self.log_result(f"Store mode activated for '{name}'. Press SPACE to capture.")
    
    def recognize_mode(self):
        """Set mode to recognize face and emotion"""
        if not self.is_camera_running:
            messagebox.showwarning("Camera Not Running", "Please start the camera first")
            return
        
        self.current_mode = "recognize"
        self.status_label.config(text="Mode: Recognize Face & Emotion", foreground="orange")
        self.log_result("Recognition mode activated")
    
    def list_known_faces(self):
        """List all known faces"""
        if not self.known_names:
            messagebox.showinfo("Known Faces", "No faces stored yet")
            return
        
        faces_list = "\n".join([f"• {name}" for name in self.known_names])
        messagebox.showinfo("Known Faces", f"Stored faces ({len(self.known_names)}):\n\n{faces_list}")
        self.log_result(f"Listed {len(self.known_names)} known faces")
    
    def start_camera(self):
        """Start camera capture"""
        try:
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                messagebox.showerror("Camera Error", "Could not open camera")
                return
            
            self.is_camera_running = True
            self.start_btn.config(state='disabled')
            self.stop_btn.config(state='normal')
            self.status_label.config(text="Camera started", foreground="green")
            
            # Start video thread
            self.video_thread = Thread(target=self.update_video, daemon=True)
            self.video_thread.start()
            
            self.log_result("Camera started successfully")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start camera: {str(e)}")
    
    def stop_camera(self):
        """Stop camera capture"""
        self.is_camera_running = False
        if self.cap:
            self.cap.release()
        
        self.start_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        self.current_mode = None
        self.status_label.config(text="Camera stopped", foreground="red")
        
        # Clear video label
        self.video_label.config(image='', text="Camera feed will appear here")
        
        self.log_result("Camera stopped")
    
    def update_video(self):
        """Update video feed"""
        while self.is_camera_running:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            # Process frame based on current mode
            if self.current_mode == "recognize":
                frame = self.process_recognition_frame(frame)
            elif self.current_mode == "store":
                frame = self.process_store_frame(frame)
            else:
                # Just show faces detection
                frame = self.process_basic_frame(frame)
            
            # Convert frame for display
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame = cv2.resize(frame, (640, 480))
            
            # Convert to PhotoImage
            image = Image.fromarray(frame)
            photo = ImageTk.PhotoImage(image=image)
            
            # Update label
            self.video_label.config(image=photo, text="")
            self.video_label.image = photo
            
            # Check for key presses (simulated with a simple approach)
            self.root.update_idletasks()
            
            time.sleep(0.03)  # ~30 FPS
    
    def process_basic_frame(self, frame):
        """Process frame for basic face detection"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
        
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
            cv2.putText(frame, "Face Detected", (x, y - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 0, 0), 2)
        
        return frame
    
    def process_store_frame(self, frame):
        """Process frame for storing faces"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
        
        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(frame, f"Ready to store: {self.store_name}", (x, y - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.putText(frame, "Press SPACE to capture", (x, y + h + 25), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        
        return frame
    
    def process_recognition_frame(self, frame):
        """Process frame for face recognition and emotion detection"""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Find faces
        face_locations = face_recognition.face_locations(rgb_frame)
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
        
        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            # Face recognition
            matches = face_recognition.compare_faces(self.known_faces, face_encoding)
            name = "Unknown"
            
            if True in matches:
                first_match_index = matches.index(True)
                name = self.known_names[first_match_index]
            
            # Emotion detection
            face_roi = rgb_frame[top:bottom, left:right]
            emotion = "Unknown"
            
            try:
                if face_roi.size > 0:
                    result = DeepFace.analyze(face_roi, actions=['emotion'], enforce_detection=False)
                    emotion = result[0]['dominant_emotion'].upper()
            except:
                emotion = "Unknown"
            
            # Draw rectangle and labels
            cv2.rectangle(frame, (left, top), (right, bottom), (0, 0, 255), 2)
            
            # Display name and emotion
            label = f"{name} - {emotion}"
            cv2.putText(frame, label, (left, top - 10), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            
            # Log recognition result
            if name != "Unknown":
                self.log_result(f"Recognized: {name} - Emotion: {emotion}")
        
        return frame
    
    def capture_face(self):
        """Capture and store current face"""
        if self.current_mode != "store" or not self.is_camera_running:
            return
        
        ret, frame = self.cap.read()
        if not ret:
            return
        
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Find faces
        face_locations = face_recognition.face_locations(rgb_frame)
        face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
        
        if face_encodings:
            # Store the first face found
            self.known_faces.append(face_encodings[0])
            self.known_names.append(self.store_name)
            self.save_known_faces()
            
            self.log_result(f"Face stored successfully for '{self.store_name}'")
            messagebox.showinfo("Success", f"Face stored for '{self.store_name}'")
            
            # Reset mode
            self.current_mode = None
            self.status_label.config(text="Face stored successfully", foreground="green")
        else:
            messagebox.showwarning("No Face", "No face detected. Please try again.")
    
    def on_key_press(self, event):
        """Handle key press events"""
        if event.keysym == 'space' and self.current_mode == "store":
            self.capture_face()
    
    def __del__(self):
        """Cleanup when app is destroyed"""
        if self.cap:
            self.cap.release()

def main():
    root = tk.Tk()
    app = FaceEmotionApp(root)
    
    # Bind key events
    root.bind('<KeyPress>', app.on_key_press)
    root.focus_set()
    
    # Handle window closing
    def on_closing():
        app.stop_camera()
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()
