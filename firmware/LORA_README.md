
# How this works on real LoRa hardware (868 MHz EU / South Africa ICASA band)

1. Air-Time Efficiency: At 16 bytes, a packet takes ~46 ms on SF7 (125 kHz) instead of saturating the 868 MHz ISM band, allowing dozens of wearables or environmental beacons to share the air without collisions.
2. Radio-Level Zero-Write Pruning: When an SX1262 / RFM95 radio triggers its DIO1 RX interrupt on a wearable, vs_lora_ingress_filter() checks the 16-byte FIFO buffer directly. If your gaze/hand ray (s) isn't aligned with that trajectory (v), it returns false and the wearable drops back into deep sleep (< 15 µA) without ever allocating memory or lighting a pixel.
3. Bridge to Phone / Mac / iPad: A LoRa wearable node (like a Heltec/RAK pocket relay or watch companion) can forward only packets where vs_lora_ingress_filter() == true over BLE to your Galaxy A57 5G, Galaxy Watch 8, iPad, or Mac.