#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <TinyGPS++.h>
#include <PubSubClient.h>
#include "secrets.h"
TinyGPSPlus gps;
WiFiClientSecure tls;
PubSubClient mqtt(tls);
unsigned long sent, retry, pulse, fault;
void reportStatus(bool missing) {
  char body[240];
  snprintf(body,sizeof(body),
           "{\"bus\":%d,\"device\":%d,\"uid\":\"%08x%08x%08x%08x\",\"ts\":%lld%s}",
           BUS, DEVICE_ID, esp_random(), esp_random(), esp_random(), esp_random(),
           (long long)time(nullptr), missing ? ",\"code\":\"gps_no_fix\"" : "");
  String topic=String("smartbus/")+BUS+(missing?"/alerts":"/heartbeat");
  mqtt.publish(topic.c_str(),body);
}
void setup() {
  Serial2.begin(9600, SERIAL_8N1, 16, 17);
  WiFi.begin(SSID, WIFI_PASSWORD);
  configTime(0, 0, "pool.ntp.org");
  tls.setCACert(CA_CERT);
  mqtt.setServer(BROKER, 8883);
  mqtt.setBufferSize(512);
}
void loop() {
  while (Serial2.available()) gps.encode(Serial2.read());
  if (WiFi.status()!=WL_CONNECTED || time(nullptr)<1700000000) return;
  if (!mqtt.connected() && millis()-retry>5000) {
    retry=millis();
    mqtt.connect(MQTT_USER, MQTT_USER, MQTT_PASSWORD);
  }
  mqtt.loop();
  if (!mqtt.connected()) return;
  unsigned long elapsed=millis();
  if (elapsed-pulse>=30000) {
    reportStatus(false);
    pulse=elapsed;
  }
  if (!gps.location.isValid() || gps.location.age()>2000) {
    if (elapsed-fault>=90000) {
      reportStatus(true);
      fault=elapsed;
    }
    return;
  }
  fault=elapsed;
  if (elapsed-sent<5000) return;
  char body[350];
  snprintf(body,sizeof(body),"{\"bus\":%d,\"uid\":\"%08x%08x%08x%08x\",\"ts\":%lld,\"lat\":%.7f,\"lon\":%.7f,\"speed\":%s,\"heading\":%s}",
    BUS,esp_random(),esp_random(),esp_random(),esp_random(),(long long)time(nullptr),
    gps.location.lat(),gps.location.lng(),gps.speed.isValid()?String(gps.speed.kmph()).c_str():"null",
    gps.course.isValid()?String(gps.course.deg()).c_str():"null");
  String topic=String("smartbus/")+BUS+"/gps";
  mqtt.publish(topic.c_str(),body);
  sent=millis();
}
