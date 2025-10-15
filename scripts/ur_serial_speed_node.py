#!/usr/bin/env python3
"""
ur_serial_speed_node.py

ROS 1 Node (Noetic), der serielle Daten von einem Arduino liest,
diese Werte in Roboter-Geschwindigkeit umwandelt und live an den UR-Roboter
via forward_velocity_controller sendet.
"""

import rospy
from geometry_msgs.msg import TwistStamped  # Für Geschwindigkeit im TCP-Raum
import serial  # Für serielle Kommunikation mit Arduino
import time

def map_value(value, in_min, in_max, out_min, out_max):
    """
    Hilfsfunktion: skaliert einen Wert von einem Bereich in einen anderen.
    z.B. Arduino 1-100 → Geschwindigkeit 0.0-max_speed

    :param value: Eingabewert (z.B. vom Arduino)
    :param in_min: Minimalwert des Eingabebereichs
    :param in_max: Maximalwert des Eingabebereichs
    :param out_min: Minimalwert des Ausgabebereichs
    :param out_max: Maximalwert des Ausgabebereichs
    :return: skaliertes Ergebnis
    """
    return (value - in_min) * (out_max - out_min) / (in_max - in_min) + out_min

def main():
    # === 1. ROS Node initialisieren ===
    rospy.init_node('ur_serial_speed_node', anonymous=True)
    # 'anonymous=True' sorgt dafür, dass ROS automatisch eine eindeutige Node-ID anhängt,
    # falls der Node mehrfach gestartet wird.

    # === 2. Parameter aus ROS Parameter Server ===
    serial_port = rospy.get_param('~serial_port', '/dev/ttyUSB0')  # Standard serieller Port
    baud_rate = rospy.get_param('~baud_rate', 115200)              # Muss zum Arduino passen
    max_speed = rospy.get_param('~max_speed', 0.3)                 # Maximale Roboter-Geschwindigkeit [m/s]

    # === 3. Serielle Verbindung zum Arduino herstellen ===
    try:
        ser = serial.Serial(serial_port, baud_rate, timeout=1)  # timeout=1s
        time.sleep(2)  # kurz warten, bis die serielle Verbindung stabil ist
        rospy.loginfo(f"Verbunden mit Arduino auf {serial_port} bei {baud_rate} Baud")
    except serial.SerialException as e:
        rospy.logerr(f"Serielle Verbindung fehlgeschlagen: {e}")
        return  # Node beenden, wenn Verbindung nicht aufgebaut werden kann

    # === 4. Publisher einrichten ===
    # Topic des forward_velocity_controller, um die TCP-Geschwindigkeit zu steuern
    pub = rospy.Publisher('/forward_velocity_controller/command', TwistStamped, queue_size=10)

    # Rate festlegen: 20 Hz (alle 50ms Daten senden)
    rate = rospy.Rate(20)

    # === 5. Haupt-Loop ===
    while not rospy.is_shutdown():
        try:
            # Prüfen, ob Daten vom Arduino vorhanden sind
            if ser.in_waiting > 0:
                line = ser.readline().decode('utf-8').strip()  # Zeile lesen und Whitespace entfernen

                if line.isdigit():  # Sicherstellen, dass die Zeile nur Zahlen enthält
                    val = int(line)

                    # Eingabewert begrenzen (1-100)
                    val = max(0, min(val, 100))

                    # Wert auf Geschwindigkeit skalieren: 1-100 → 0.0-max_speed
                    speed = map_value(val, 0, 100, 0.0, max_speed)

                    # === 6. TwistStamped Nachricht erstellen ===
                    msg = TwistStamped()
                    msg.header.stamp = rospy.Time.now()  # Zeitstempel setzen
                    msg.twist.linear.x = speed           # Geschwindigkeit entlang X-Achse
                    msg.twist.linear.y = 0.0
                    msg.twist.linear.z = 0.0
                    msg.twist.angular.x = 0.0
                    msg.twist.angular.y = 0.0
                    msg.twist.angular.z = 0.0

                    # Nachricht publishen
                    pub.publish(msg)

                    rospy.loginfo(f"Arduino: {val} → Robotergeschwindigkeit: {speed:.3f} m/s")

        except Exception as e:
            rospy.logwarn(f"Fehler beim Lesen oder Verarbeiten der Daten: {e}")

        # Sleep, um die Loop-Rate einzuhalten
        rate.sleep()

    # Serielle Verbindung sauber schließen, wenn Node beendet wird
    ser.close()

# === Entry Point ===
if __name__ == '__main__':
    try:
        main()
    except rospy.ROSInterruptException:
        # Sauberer Abbruch bei Strg+C
        pass
