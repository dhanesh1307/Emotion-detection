import cv2
import mediapipe as mp
import mysql.connector
import time
import sys

# ================== GET EMPLOYEE ID FROM FLASK ==================
employee_id = int(sys.argv[1])
print("Running for Employee ID:", employee_id)

# ================== DATABASE CONNECTION ==================
conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root",
    database="emotion_db"
)
cursor = conn.cursor()

# ================== MEDIAPIPE ==================
mp_face_mesh = mp.solutions.face_mesh
mp_hands = mp.solutions.hands

face_mesh = mp_face_mesh.FaceMesh(refine_landmarks=True)
hands = mp_hands.Hands()

cap = cv2.VideoCapture(0)

def get_point(lm, w, h):
    return int(lm.x * w), int(lm.y * h)

# ================== VARIABLES ==================
last_insert_time = 0
prev_emotion = ""

# ================== MAIN LOOP ==================
while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    face_results = face_mesh.process(rgb)
    hand_results = hands.process(rgb)

    emotion = "Neutral"

    if face_results.multi_face_landmarks:
        for face_landmarks in face_results.multi_face_landmarks:

            # ===== LANDMARKS =====
            left_eye_top = face_landmarks.landmark[159]
            left_eye_bottom = face_landmarks.landmark[145]
            right_eye_top = face_landmarks.landmark[386]
            right_eye_bottom = face_landmarks.landmark[374]

            left_eyebrow = face_landmarks.landmark[65]
            left_eye = face_landmarks.landmark[33]

            mouth_left = face_landmarks.landmark[61]
            mouth_right = face_landmarks.landmark[291]
            mouth_top = face_landmarks.landmark[13]
            mouth_bottom = face_landmarks.landmark[14]

            nose = face_landmarks.landmark[1]
            mouth_center = face_landmarks.landmark[13]

            # ===== PIXELS =====
            le_top = get_point(left_eye_top, w, h)
            le_bottom = get_point(left_eye_bottom, w, h)
            re_top = get_point(right_eye_top, w, h)
            re_bottom = get_point(right_eye_bottom, w, h)

            eyebrow_pt = get_point(left_eyebrow, w, h)
            eye_pt = get_point(left_eye, w, h)

            ml = get_point(mouth_left, w, h)
            mr = get_point(mouth_right, w, h)
            mt = get_point(mouth_top, w, h)
            mb = get_point(mouth_bottom, w, h)

            nose_pt = get_point(nose, w, h)
            mouth_pt = get_point(mouth_center, w, h)

            # ===== MEASUREMENTS =====
            eye_open = (abs(le_top[1] - le_bottom[1]) + abs(re_top[1] - re_bottom[1])) / 2
            eyebrow_dist = abs(eyebrow_pt[1] - eye_pt[1])
            mouth_width = abs(ml[0] - mr[0])
            mouth_height = abs(mt[1] - mb[1])

            # ===== EMOTION LOGIC =====

            # 😨 FEAR / STRESS
            if hand_results.multi_hand_landmarks:
                for hand_landmarks in hand_results.multi_hand_landmarks:
                    for lm in hand_landmarks.landmark:
                        hx, hy = get_point(lm, w, h)

                        if (abs(hx - nose_pt[0]) < 50 and abs(hy - nose_pt[1]) < 50) or \
                           (abs(hx - mouth_pt[0]) < 50 and abs(hy - mouth_pt[1]) < 50):
                            emotion = "Fear/Stress"

            # 😲 SURPRISE
            elif eye_open >= 15:
                emotion = "Surprised"

            # 😠 ANGRY
            elif eyebrow_dist < 24:
                emotion = "Neutral"

            # 😄 HAPPY
            elif mouth_width > =63:
                emotion = "Happy"

            else:
                emotion = "Neutral"

            # ================== STORE IN DATABASE ==================
            current_time = time.time()

            if (current_time - last_insert_time > 3) and (emotion != prev_emotion):
                try:
                    sql = "INSERT INTO emotion_logs (employee_id, emotion) VALUES (%s, %s)"
                    cursor.execute(sql, (employee_id, emotion))
                    conn.commit()

                    print("Stored:", emotion)

                except Exception as e:
                    print("DB Error:", e)

                last_insert_time = current_time
                prev_emotion = emotion

            # ===== DRAW LANDMARKS =====
            for lm in face_landmarks.landmark:
                x, y = get_point(lm, w, h)
                cv2.circle(frame, (x, y), 1, (0, 255, 0), -1)

            # DEBUG TEXT
            cv2.putText(frame, f"Eye:{int(eye_open)} Brow:{int(eyebrow_dist)}",
                        (10, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,0), 2)
            cv2.putText(frame, f"MouthW:{int(mouth_width)} MouthH:{int(mouth_height)}",
                        (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,0), 2)

    # ===== DISPLAY =====
    cv2.putText(frame, f"Emotion: {emotion}",
                (30, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (0, 0, 255),
                3)

    cv2.imshow("Emotion Detection (DB Connected)", frame)

    if cv2.waitKey(1) & 0xFF == 27:
        break

# ================== CLEANUP ==================
cap.release()
cv2.destroyAllWindows()
cursor.close()
conn.close()