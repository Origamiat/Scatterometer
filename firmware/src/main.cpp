#include <Arduino.h>
#include <ADC.h>
#include <AnalogBufferDMA.h>
#define SENSOR_OUTPUT 14
#define SENSOR_INPUT 5
#define LASER_INPUT 6

// put function declarations here:
int set_laser(uint8_t value);
int set_sensor(uint8_t value);
int send_response(uint8_t response);
int read_command();
int start_sampling(uint32_t sample_rate, uint8_t flags);
int stop_sampling();
int maybe_send_package();


// same values as the ones on the frontend
enum CmdType : uint8_t {
    CMD_LASER = 1,
    CMD_SENSOR = 2,
    CMD_SCAN = 3,
    CMD_CALIBRATE = 4,
    CMD_ABORT = 12,
    CMD_KEEPALIVE = 13
};

enum RespType : uint8_t {
    RESP_DATA = 1,
    RESP_ERROR = 2,
    RESP_ACK = 3
};

enum ErrorCode : uint8_t {
      ERROR_INCOMPLETE_READ = 1,
      ERROR_FULL_BUFFER = 2,
      ERROR_UNKNOWN_COMMAND = 3,
      ERROR_INVALID_PARAM_LASER = 4,
      ERROR_INVALID_PARAM_SENSOR = 5
};

struct __attribute__((packed)) ScanDataPacket {
    uint8_t msg_type = RESP_DATA;
    uint8_t flags = 0;
    uint32_t packet_id = 0;
    uint32_t start_time = 0;
    uint32_t sample_rate = 100000;
    uint16_t intensities[1024];
};
// some global variables
constexpr uint32_t DEFAULT_SCANNING_RATE = 100000;
constexpr int SAMPLES_PER_PACKET = 1024;
bool runningScan = false;
bool sensorOn = false;
bool laserOn = false;
uint32_t scan_rate;
uint32_t current_packet_id = 0;
uint32_t scan_flags;
uint32_t scan_start_us;
uint32_t packet_start_us;

// DMA specific global variables
DMAMEM volatile static uint16_t __attribute__((aligned(32))) dma_buffer_1[SAMPLES_PER_PACKET];
DMAMEM volatile static uint16_t __attribute__((aligned(32))) dma_buffer_2[SAMPLES_PER_PACKET];
ADC* adc = new ADC();
AnalogBufferDMA abdma(dma_buffer_1, SAMPLES_PER_PACKET, dma_buffer_2, SAMPLES_PER_PACKET);

void setup() {
  // put your setup code here, to run once:
  Serial.begin(9600); // baud rate shouldn't matter, but still need to pass something
  Serial.setTimeout(10);
  SerialUSB1.begin(9600);
  while (!SerialUSB1 && millis() < 3000) {
    ; // wait up to 3s for the debug terminal to reconnect after flashing
  }

  delay(100);
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(LASER_INPUT, OUTPUT);
  pinMode(SENSOR_INPUT, OUTPUT);
  pinMode(SENSOR_OUTPUT, INPUT_DISABLE);

  delay(100);
  adc->adc0->setAveraging(1);
  adc->adc0->setResolution(12);  // Teensy 4.1 native max is 12-bit (0..4095)
  adc->adc0->setConversionSpeed(ADC_CONVERSION_SPEED::HIGH_SPEED);
  adc->adc0->setSamplingSpeed(ADC_SAMPLING_SPEED::HIGH_SPEED);

  // Links ADC0 DMA requests to the two ping-pong buffers and enables the buffer-full ISR
  abdma.init(adc, ADC_0);
  delay(100);
  set_sensor(1  );
  start_sampling(1000, 0);
}

void loop() {
  // put your main code here, to run repeatedly:
  // maybe_sample_sensor();
  read_command();
  // SerialUSB1.println("finished reading");
  maybe_send_package();
  // SerialUSB1.println("finished possibly writing");
}

void send_ack(bool ok, uint8_t cmd_type, uint8_t seq_id) {
    uint8_t frame[4] = {RESP_ACK, static_cast<uint8_t>(ok ? 1 : 0), cmd_type, seq_id};
    Serial.write(frame, sizeof(frame));
}

void send_error(uint8_t code) {
    uint8_t frame[2] = {RESP_ERROR, code};
    Serial.write(frame, sizeof(frame));
}

int maybe_send_package(){
  if (runningScan && abdma.interrupted()){
    volatile uint16_t* filled_buf = abdma.bufferLastISRFilled();
    ScanDataPacket pkt;
    pkt.flags = scan_flags;
    pkt.packet_id = current_packet_id++;
    pkt.start_time = packet_start_us;
    pkt.sample_rate = scan_rate;

    // Next buffer started filling on the very next timer tick
    packet_start_us = micros() - scan_start_us;

    arm_dcache_delete(const_cast<uint16_t*>(filled_buf), sizeof(pkt.intensities));
    memcpy(pkt.intensities, const_cast<const uint16_t*>(filled_buf), sizeof(pkt.intensities));
    abdma.clearInterrupt();

    Serial.write(reinterpret_cast<const uint8_t*>(&pkt), sizeof(pkt));
  //   uint16_t min_val = 4095;
  //   uint16_t max_val = 0;
  //   for (size_t i = 0; i < SAMPLES_PER_PACKET; ++i) {
  //       uint16_t v = pkt.intensities[i];
  //       if (v < min_val) min_val = v;
  //       if (v > max_val) max_val = v;
  //   }
  //   SerialUSB1.printf("pkt %lu | first=%u min=%u max=%u\n", pkt.packet_id, pkt.intensities[0], min_val, max_val);
  // }

  for (size_t i = 0; i < SAMPLES_PER_PACKET; ++i) {
        SerialUSB1.print(pkt.intensities[i]);
        if (i + 1 < SAMPLES_PER_PACKET) {
            SerialUSB1.print(", ");
        }
    }
    SerialUSB1.println();
}
return 0;
}

int read_command() {
  if(Serial.available() == 0)
    return -1;

  uint8_t command_type;
  Serial.readBytes((char *)&command_type, 1);

  uint8_t seq_id;
  int read_seq_id = Serial.readBytes((char*)&seq_id, 1);
  if (read_seq_id == 0) {
    send_error(ERROR_INCOMPLETE_READ);
    return -1;
  }

  switch (command_type) {
    case CMD_LASER:
      {
        uint8_t read_on_off;
        int read_var = Serial.readBytes((char *)&read_on_off, 1);
        if (read_var == 0) {
          send_error(ERROR_INCOMPLETE_READ);
          return -1; // No value received
        } else {
          set_laser(read_on_off);
        }
        break;
      }
    case CMD_SENSOR:
      {
        uint8_t read_on_off;
        int read_var = Serial.readBytes((char *)&read_on_off, 1);
        if (read_var == 0) {
          send_error(ERROR_INCOMPLETE_READ);
          return -1; // No value received
        } else {
          set_sensor(read_on_off);
        }
        break;
      }
    case CMD_ABORT:
      {
        set_laser(0);
        set_sensor(0);
        stop_sampling();
        break;
      }
    case CMD_SCAN:
      {
        uint8_t flags;
        uint32_t sample_rate;
        int read_var = Serial.readBytes((char *)&sample_rate, 4);
        int read_flags = Serial.readBytes((char *)&flags, 1);
        if(read_var != 4 || read_flags != 1){
          send_error(ERROR_INCOMPLETE_READ);
          return -1;
        }
        // TODO: whatever flags should do
        set_laser(1);
        set_sensor(1);
        start_sampling(sample_rate, flags);
        break;
    }
    case CMD_CALIBRATE:
      {
        //same as scanning but no flags and default sample rate
        set_laser(1);
        set_sensor(1); 
        start_sampling(DEFAULT_SCANNING_RATE, 0);
        break;
      }
    case CMD_KEEPALIVE: 
      {
        // TODO: idle timer
        break;
      }
    default:
      {
        send_error(ERROR_UNKNOWN_COMMAND);
        send_ack(false, command_type, seq_id);
        return -1;
      }
  }
  send_ack(true, command_type, seq_id);
  SerialUSB1.println("ack " + String(command_type) + "command, id " + String(seq_id));
  return 0;
}

int start_sampling(uint32_t sample_rate, uint8_t flags){
  adc->adc0->stopTimer();
  abdma.clearInterrupt();
  scan_flags = flags;
  scan_rate = sample_rate;
  current_packet_id = 0;
  scan_start_us = micros();
  packet_start_us = 0;
  runningScan = true;

  // Starts the hardware PIT -> ADC -> DMA chain at exact rate_hz
  adc->adc0->startSingleRead(SENSOR_OUTPUT);
  adc->adc0->startTimer(sample_rate);

  SerialUSB1.println("started sampling");
  return 0;
}

int stop_sampling() {
    adc->adc0->stopTimer();
    runningScan = false;
    return 0;
}

int set_laser(uint8_t value) {
  if (value == 1) {
    digitalWrite(LASER_INPUT, HIGH); 
    laserOn = true;
  } else if (value == 0) {
    digitalWrite(LASER_INPUT, LOW); 
    laserOn = false;
  } else {
    SerialUSB1.printf("invalid laser param %u", value);
    send_error(ERROR_INVALID_PARAM_LASER);
  }
  SerialUSB1.println("laser set to" + String(value));
  return 0;
}

int set_sensor(uint8_t value) {
  if (value == 1) {
    digitalWrite(SENSOR_INPUT, HIGH); 
    sensorOn = true;
  } else if (value == 0) {
    digitalWrite(SENSOR_INPUT, LOW);
    sensorOn = false; 
  } else {
    SerialUSB1.printf("invalid sensor param %u", value);
    send_error(ERROR_INVALID_PARAM_SENSOR);
  }
  SerialUSB1.println("sensor set to" + String(value));
  return 0;
}