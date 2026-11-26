#include <EEPROM.h>
#include <DHT.h>
#include <LiquidCrystal.h>
#include <Servo.h>
#include <IRremote.hpp>
DHT dht(2,DHT11);
LiquidCrystal lcd(12,11,10,8,7,4);
Servo damper;
const int EN=3, IN1=5, IN2=6, WHITE_LED=9, LDR=A0, SERVO_PIN=A1, IR_PIN=A2, RED_LED=A3, BUZZER=A4;
bool systemOn=true, autoMode=true, lightOn=false, sensorError=true, sensorReady=false, alarm=false, acknowledged=false;
float temp=0, humidity=0;
int light=0, fanPercent=0, damperAngle=0, previousAngle=-1;
int vent=75, hot=90, humid=70, dark=300;
byte faults=0;
bool stopped=false;
unsigned long lastGood=0, secondsUp=0, uptimeTick=0, diagnosticStart=0, packetStart=0;
bool diagnostic=false;
struct Settings { uint16_t magic; int v,t,h,l; uint16_t check; };
bool validSettings(int v,int t,int h,int l){return v>=65&&v<=85&&t>=86&&t<=105&&t>=v+10&&h>=40&&h<=90&&l>=100&&l<=900;}
uint16_t checksum(int v,int t,int h,int l){return 0xA53C ^ v ^ (t<<1) ^ (h<<2) ^ (l<<3);}
void saveSettings(){Settings x={0xB405,vent,hot,humid,dark,checksum(vent,hot,humid,dark)}; EEPROM.put(0,x);}
void loadSettings(){Settings x;EEPROM.get(0,x);if(x.magic==0xB405&&validSettings(x.v,x.t,x.h,x.l)&&x.check==checksum(x.v,x.t,x.h,x.l)){vent=x.v;hot=x.t;humid=x.h;dark=x.l;}}
void shutdown(){systemOn=false;stopped=true;diagnostic=false;fanPercent=0;damperAngle=0;lightOn=false;acknowledged=false;digitalWrite(EN,LOW);}

unsigned long lastSensor=0,lastLight=0,lastDisplay=0;
char packet[40]; byte pos=0; bool receiving=false, overflow=false;
void setup(){
 Serial.begin(9600); loadSettings(); uptimeTick=millis();
 pinMode(EN,OUTPUT); pinMode(IN1,OUTPUT); pinMode(IN2,OUTPUT);
 pinMode(WHITE_LED,OUTPUT); pinMode(RED_LED,OUTPUT); pinMode(BUZZER,OUTPUT);
 digitalWrite(EN,LOW); digitalWrite(IN1,HIGH); digitalWrite(IN2,LOW);
 digitalWrite(WHITE_LED,LOW); digitalWrite(RED_LED,LOW); digitalWrite(BUZZER,LOW);
 dht.begin(); lcd.begin(16,2); damper.attach(SERVO_PIN); damper.write(0);
 IrReceiver.begin(IR_PIN,DISABLE_LED_FEEDBACK); lcd.print(F("BMS FINAL"));
}
void handleRemote(){
 if(!IrReceiver.decode()) return;
 unsigned int cmd=IrReceiver.decodedIRData.command;
 bool valid=IrReceiver.decodedIRData.protocol==NEC && IrReceiver.decodedIRData.address==0 && !(IrReceiver.decodedIRData.flags & IRDATA_FLAGS_IS_REPEAT);
 IrReceiver.resume(); if(!valid)return;
 if(cmd==0x45){if(stopped)return; diagnostic=false;systemOn=!systemOn; acknowledged=false; if(systemOn)autoMode=true; else {fanPercent=0;damperAngle=0;lightOn=false;}return;}
 if(!systemOn||diagnostic)return;
 if(cmd==0x19)autoMode=false;
 if(cmd==0x16)autoMode=true;
 if(autoMode)return;
 switch(cmd){case 0x0C:fanPercent=0;damperAngle=0;break;case 0x18:fanPercent=50;damperAngle=45;break;case 0x5E:fanPercent=75;damperAngle=67;break;case 0x08:fanPercent=100;damperAngle=90;break;case 0x1C:lightOn=true;break;case 0x5A:lightOn=false;break;}
}
void handleComputer(){
 if(receiving && millis()-packetStart>1000){receiving=false;pos=0;shutdown();}
 while(Serial.available()){
 char c=Serial.read();
 if(c=='!'){receiving=false;shutdown();continue;}
 if(c=='@'){receiving=true;pos=0;overflow=false;packetStart=millis();continue;}
 if(receiving){
 if(c=='\n'){receiving=false;packet[pos]=0; int v,t,h,l;char extra;
 if(!overflow && systemOn && sscanf(packet,"%d,%d,%d,%d%c",&v,&t,&h,&l,&extra)==4 && v>=65 && v<=85 && t>=86 && t<=105 && t>=v+10 && h>=40 && h<=90 && l>=100 && l<=900){if(vent!=v||hot!=t||humid!=h||dark!=l){vent=v;hot=t;humid=h;dark=l;saveSettings();}}
 }else if(pos<sizeof(packet)-1)packet[pos++]=c;else overflow=true;
 continue;}
 if(c=='R'){stopped=false;systemOn=true;diagnostic=false;autoMode=true;continue;}
 if(!systemOn)continue;
 if(c=='X'){diagnostic=false;autoMode=true;continue;}
 if(c=='T'){diagnostic=true;diagnosticStart=millis();autoMode=false;fanPercent=0;damperAngle=0;lightOn=false;continue;}
 if(diagnostic)continue;
 if(c=='K'){if(alarm)acknowledged=true;continue;}
 if(c=='A'){autoMode=true;continue;} if(c=='M'){autoMode=false;continue;} if(autoMode)continue;
 switch(c){case '0':fanPercent=0;break;case '1':fanPercent=50;break;case '2':fanPercent=75;break;case '3':fanPercent=100;break;case '4':damperAngle=0;break;case '5':damperAngle=45;break;case '6':damperAngle=67;break;case '7':damperAngle=90;break;case 'L':lightOn=true;break;case 'D':lightOn=false;break;}
 }
}
void automaticControl(){
 if(lastLight==0)lightOn=false;else if(light<dark)lightOn=true;else if(light>dark+40)lightOn=false;
 if(sensorError || temp<vent){fanPercent=0;damperAngle=0;}
 else if(temp<vent+5){fanPercent=50;damperAngle=45;}
 else if(temp<vent+10){fanPercent=75;damperAngle=67;}
 else{fanPercent=100;damperAngle=90;}
}
void runDiagnostic(){
 unsigned long elapsed=millis()-diagnosticStart;
 if(elapsed>=18000){diagnostic=false;autoMode=true;return;}
 fanPercent=(elapsed>=4000&&elapsed<7000)?100:0;
 damperAngle=(elapsed>=9000&&elapsed<11000)?45:(elapsed>=11000&&elapsed<13000)?90:0;
 lightOn=elapsed<3000;
}
void updateOutputs(){
 int speed=systemOn?fanPercent:0;
 digitalWrite(EN,micros()%10000UL < speed*100UL);
 digitalWrite(WHITE_LED,systemOn&&lightOn);
 int target=systemOn?damperAngle:0;
 if(target!=previousAngle){damper.write(target);previousAngle=target;}
 byte next=0;
 if(systemOn&&sensorReady){if(sensorError)next=1;else{if(temp>hot)next|=2;if(humidity>humid)next|=4;}}
 if(!next || (next & ~faults))acknowledged=false;
 faults=next;alarm=next!=0;
 bool testAlarm=diagnostic && millis()-diagnosticStart>=15000 && millis()-diagnosticStart<18000;
 digitalWrite(RED_LED,(alarm&&(acknowledged||millis()%1000<500))||(testAlarm&&millis()%1000<500));
 digitalWrite(BUZZER,(alarm&&!acknowledged&&millis()%1000<500)||(testAlarm&&millis()%1000<500));
}
void updateDisplay(){
 lcd.clear();if(!systemOn){lcd.print(F("SYSTEM OFF"));lcd.setCursor(0,1);lcd.print(F("Standby"));Serial.print(F("Mode: STANDBY | Temp: ERROR | Humidity: ERROR | Fan: 0% | Damper: 0 | Light: "));Serial.print(light);Serial.print(F(" | LED: OFF | Alarm: DISABLED | Stop: "));Serial.print(stopped?F("YES"):F("NO"));Serial.print(F(" | Uptime: "));Serial.println(secondsUp);return;}
 if(!sensorReady)lcd.print(F("Reading sensors"));else if(sensorError)lcd.print(F("SENSOR ERROR"));else{lcd.print(F("T:"));lcd.print(temp,1);lcd.print(F("F H:"));lcd.print(humidity,0);lcd.print('%');}
 lcd.setCursor(0,1);
 if(alarm){lcd.print(acknowledged?F("ACK: "):F("ALARM: "));if(faults&1)lcd.print(F("SENSOR"));else if(faults&2)lcd.print(F("HOT"));else lcd.print(F("HUMID"));}
 else{lcd.print(autoMode?F("AUTO F:"):F("MAN F:"));lcd.print(fanPercent);lcd.print('%');}
 Serial.print(F("Mode: "));Serial.print(diagnostic?F("TEST"):autoMode?F("AUTO"):F("MANUAL"));
 Serial.print(F(" | Temp: "));if(sensorError)Serial.print(F("ERROR"));else Serial.print(temp);
 Serial.print(F(" | Humidity: "));if(sensorError)Serial.print(F("ERROR"));else Serial.print(humidity);
 Serial.print(F(" | Fan: "));Serial.print(fanPercent);Serial.print('%');
 Serial.print(F(" | Damper: "));Serial.print(damperAngle);
 Serial.print(F(" | Light: "));Serial.print(light);
 Serial.print(F(" | LED: "));Serial.print(lightOn?F("ON"):F("OFF"));
 Serial.print(F(" | Alarm: "));Serial.print(alarm?F("ACTIVE"):F("NORMAL"));
 Serial.print(F(" | Ack: "));Serial.print(acknowledged?F("YES"):F("NO"));
 Serial.print(F(" | Vent: "));Serial.print(vent);Serial.print(F(" | Hot: "));Serial.print(hot);Serial.print(F(" | Humid: "));Serial.print(humid);Serial.print(F(" | Dark: "));Serial.print(dark);Serial.print(F(" | Faults: "));Serial.print(faults);Serial.print(F(" | Uptime: "));Serial.print(secondsUp);Serial.print(F(" | Stop: NO | Test: "));Serial.println(diagnostic?F("YES"):F("NO"));
}
void loop(){handleRemote();handleComputer();unsigned long now=millis();
 while(now-uptimeTick>=1000){uptimeTick+=1000;secondsUp++;}
 if(now-lastSensor>=2000&&IrReceiver.isIdle()){lastSensor=now;digitalWrite(EN,LOW);float t=dht.readTemperature(true),h=dht.readHumidity();sensorReady=true;sensorError=isnan(t)||isnan(h);if(!sensorError){temp=t;humidity=h;lastGood=now;}}
 if(now-lastLight>=200){lastLight=now;light=analogRead(LDR);}
 if(now-lastGood>7000){sensorReady=true;sensorError=true;}
 if(diagnostic)runDiagnostic();
 if(systemOn&&autoMode)automaticControl();updateOutputs();if(now-lastDisplay>=1000){lastDisplay=now;digitalWrite(EN,LOW);updateDisplay();}
}
