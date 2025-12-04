import cv2
import numpy as np
from picamera2 import Picamera2
import time
import RPi.GPIO as GPIO

print("🚀 SmartBin - Version SERVOMOTEUR MG90 [-180° à 180°]")

# --- Configuration ---
SERVO_PIN = 18
ANGLE_NEUTRAL = 90  # Position neutre (physique 90°)

def setup_servo():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(SERVO_PIN, GPIO.OUT)
    pwm = GPIO.PWM(SERVO_PIN, 50)
    pwm.start(0)
    print("✅ Servomoteur initialisé")
    return pwm

def set_servo_angle(pwm, angle):
    """Déplace le servo dans [-180,180] et conversion pour MG90"""
    if angle < -180:
        angle = -180
    elif angle > 180:
        angle = 180
    # Conversion [-180,180] -> [0,180] physique
    pwm_angle = (angle + 180) / 2
    duty = 2.5 + (pwm_angle / 180.0) * 10
    pwm.ChangeDutyCycle(duty)
    time.sleep(0.5)
    pwm.ChangeDutyCycle(0)
    print(f"🎯 Servo déplacé à {angle}° (PWM={duty:.2f}%)")

def capture_with_picamera2():
    global picam2
    if picam2 is None:
        picam2 = Picamera2()
        config = picam2.create_still_configuration(main={"size": (640, 480)})
        picam2.configure(config)
        picam2.start()
        time.sleep(2)
    frame = picam2.capture_array()
    return cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

def simple_segmentation(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 100, 255, cv2.THRESH_BINARY)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5,5), np.uint8))
    return mask

def correct_classification(frame, mask):
    mask_pixels = mask > 0
    object_size = np.sum(mask_pixels)
    if object_size < 50000:
        return "NO_OBJECT", object_size
    masked_frame = cv2.bitwise_and(frame, frame, mask=mask)
    gray = cv2.cvtColor(masked_frame, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(masked_frame, cv2.COLOR_BGR2HSV)
    brightness = np.mean(gray[mask_pixels])
    brightness_std = np.std(gray[mask_pixels])
    saturation = np.mean(hsv[:,:,1][mask_pixels])
    # Classification simple
    if brightness > 170 and 15 < saturation < 60 and brightness_std < 15:
        return "PAPER", object_size
    elif brightness_std > 18:
        return "METAL", object_size
    else:
        return "PLASTIC", object_size

# --- Initialisation ---
picam2 = None
servo_pwm = setup_servo()
results = []

try:
    while True:
        user_input = input("\nAppuyez sur ENTREE pour analyser ou 'q' pour quitter: ")
        if user_input.lower() == 'q':
            break
        
        frame = capture_with_picamera2()
        mask = simple_segmentation(frame)
        material, size = correct_classification(frame, mask)

        # --- Logique de tri ---
        if material == "PLASTIC":
            decision = "✅ RECYCLABLE"
            servo_angle = 180
            recyclable = "Oui"
        else:
            decision = "❌ NON RECYCLABLE"
            servo_angle = -180
            recyclable = "Non"

        # Déplacer le servo
        set_servo_angle(servo_pwm, servo_angle)

        # Affichage résultat
        print(f"Matériau: {material} | Recyclable: {recyclable} | Taille objet: {size} px")

except KeyboardInterrupt:
    print("\n🛑 Arrêt demandé")
finally:
    # On laisse le servo dans la dernière position
    servo_pwm.stop()
    GPIO.cleanup()
    print("✅ Système arrêté")
