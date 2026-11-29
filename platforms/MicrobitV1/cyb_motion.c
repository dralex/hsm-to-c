/* -----------------------------------------------------------------------------
 * HSM-to-C platform HAL
 *
 * BBC micro:bit v1: the motion sensor - acceleration, gestures, compass
 * (v1.3: MMA8653 and MAG3110, v1.5: LSM303AGR)
 *
 * Copyright (C) 2026 Alexey Fedoseev <aleksey@fedoseev.net>
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 3 of the License, or (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public License
 * along with this program. If not, see https://www.gnu.org/licenses/
 *
 * ----------------------------------------------------------------------------- */

#include <math.h>
#include <stdint.h>

#include "cyb_board.h"
#include "cyb_motion.h"
#include "cyb_nrf51.h"
#include "cyb_timer.h"
#include "sm.h"

/* The internal I2C bus */
#define PIN_SCL 0UL
#define PIN_SDA 30UL
#define AXES 3

/* The chips (7-bit addresses) and their identity registers */
#define MMA8653_ADDRESS 0x1DU
#define MMA8653_WHO_AM_I 0x0DU
#define MMA8653_ID 0x5AU
#define MMA8653_OUT_X_MSB 0x01U
#define MMA8653_XYZ_DATA_CFG 0x0EU
#define MMA8653_CTRL_REG1 0x2AU
#define MMA8653_50HZ_ACTIVE 0x21U
#define MAG3110_ADDRESS 0x0EU
#define MAG3110_WHO_AM_I 0x07U
#define MAG3110_ID 0xC4U
#define MAG3110_OUT_X_MSB 0x01U
#define MAG3110_SYSMOD 0x08U
#define MAG3110_CTRL_REG1 0x10U
#define MAG3110_CTRL_REG2 0x11U
#define MAG3110_AUTO_RESET_RAW 0xA0U
#define MAG3110_20HZ_ACTIVE 0x41U
#define MAG3110_NT 100L
#define LSM303_A_ADDRESS 0x19U
#define LSM303_A_WHO_AM_I 0x0FU
#define LSM303_A_ID 0x33U
#define LSM303_A_CTRL_REG1 0x20U
#define LSM303_A_CTRL_REG4 0x23U
#define LSM303_A_OUT_X_L 0x28U
#define LSM303_A_50HZ_XYZ 0x47U
#define LSM303_A_BDU_2G 0x80U
#define LSM303_M_ADDRESS 0x1EU
#define LSM303_M_WHO_AM_I 0x4FU
#define LSM303_M_ID 0x40U
#define LSM303_M_CFG_REG_A 0x60U
#define LSM303_M_CFG_REG_C 0x62U
#define LSM303_M_OUTX_L 0x68U
#define LSM303_M_50HZ 0x08U
#define LSM303_M_DRDY 0x01U
#define LSM303_M_NT 150L
#define AUTO_INCREMENT 0x80U
/* mg of a count: 10 bits at +-2 g, as MakeCode reads them */
#define MMA8653_SHIFT 6
#define MG_PER_COUNT 4L
#define LSM303_A_DIVIDER 16L

/* The gestures of the DAL: mg, samples */
#define TILT 800L
#define FREEFALL 400L
#define SHAKE_LEVEL 400L
#define SHAKE_COUNT 4
#define SHAKE_DAMPING 10
#define SHAKE_RTX 30
#define POSTURE_DAMPING 5
/* the samples caught up after the loop was late */
#define CATCH_UP 32

#define DEGREES_PER_TURN 360.0f
#define RIGHT_ANGLE 90.0f
#define HALF_TURN 180.0f
#define PI_F 3.14159265f

typedef enum { NO_CHIP, MMA8653, LSM303_A, MAG3110, LSM303_M, EMULATED } Chip;
typedef enum { NONE, TILT_LEFT, TILT_RIGHT, LOGO_DOWN, LOGO_UP, FACE_UP, FACE_DOWN, FREE_FALL,
               SHAKE } Posture;

static const CybSignal gesture_signals[] = {
    CYB_EMPTY_SIG, GESTURE_TILT_LEFT_SIG, GESTURE_TILT_RIGHT_SIG, GESTURE_LOGO_DOWN_SIG,
    GESTURE_LOGO_UP_SIG, GESTURE_FACE_UP_SIG, GESTURE_FACE_DOWN_SIG, GESTURE_FREEFALL_SIG,
    GESTURE_SHAKE_SIG};
#define GESTURES (sizeof(gesture_signals) / sizeof(gesture_signals[0]))

static Chip accel_chip;
static Chip mag_chip;
static int accel_wanted;
static int mag_wanted;
static unsigned long last_sample;
static long accel[AXES];     /* mg, the axes of MakeCode */
static long mag[AXES];       /* nT, north east down */
static long mag_min[AXES], mag_max[AXES];
static int mag_seen;

static struct {
    int x, y, z;
    int count;
    int timer;
    int shaken;
} shake;
static Posture current = NONE;
static Posture last = NONE;
static int sigma;

#ifdef CYB_EMULATOR
static long simulated_accel[AXES];
static long simulated_mag[AXES];

void cyb_motion_simulate_accel(long x, long y, long z)
{
    simulated_accel[0] = x;
    simulated_accel[1] = y;
    simulated_accel[2] = z;
}

void cyb_motion_simulate_mag(long x, long y, long z)
{
    simulated_mag[0] = x;
    simulated_mag[1] = y;
    simulated_mag[2] = z;
}
#endif

#ifndef CYB_EMULATOR
/* ---- the I2C bus: every wait has a time limit ---- */

static int twi_wait(volatile uint32_t *event)
{
    for (unsigned long i = 0; i < CYB_WAIT_LIMIT; i++) {
        if (NRF_TWI0->EVENTS_ERROR) {
            NRF_TWI0->EVENTS_ERROR = 0;
            NRF_TWI0->ERRORSRC = NRF_TWI0->ERRORSRC;
            NRF_TWI0->TASKS_STOP = 1;
            (void)cyb_board_wait_event(&NRF_TWI0->EVENTS_STOPPED);
            NRF_TWI0->SHORTS = 0;
            return 0;
        }
        if (*event) {
            *event = 0;
            return 1;
        }
    }
    NRF_TWI0->SHORTS = 0;
    return 0;
}

static void twi_start(uint8_t address)
{
    NRF_TWI0->ADDRESS = address;
    NRF_TWI0->EVENTS_TXDSENT = 0;
    NRF_TWI0->EVENTS_RXDREADY = 0;
    NRF_TWI0->EVENTS_STOPPED = 0;
    NRF_TWI0->EVENTS_ERROR = 0;
}

static int twi_write(uint8_t address, uint8_t reg, uint8_t value)
{
    twi_start(address);
    NRF_TWI0->TXD = reg;
    NRF_TWI0->TASKS_STARTTX = 1;
    if (!twi_wait(&NRF_TWI0->EVENTS_TXDSENT)) {
        return 0;
    }
    NRF_TWI0->TXD = value;
    if (!twi_wait(&NRF_TWI0->EVENTS_TXDSENT)) {
        return 0;
    }
    NRF_TWI0->TASKS_STOP = 1;
    return twi_wait(&NRF_TWI0->EVENTS_STOPPED);
}

static int twi_read(uint8_t address, uint8_t reg, uint8_t *data, unsigned count)
{
    twi_start(address);
    NRF_TWI0->TXD = reg;
    NRF_TWI0->TASKS_STARTTX = 1;
    if (!twi_wait(&NRF_TWI0->EVENTS_TXDSENT)) {
        return 0;
    }
    NRF_TWI0->SHORTS = count == 1 ? TWI_SHORTS_BB_STOP : TWI_SHORTS_BB_SUSPEND;
    NRF_TWI0->TASKS_STARTRX = 1;
    for (unsigned i = 0; i < count; i++) {
        if (!twi_wait(&NRF_TWI0->EVENTS_RXDREADY)) {
            return 0;
        }
        data[i] = (uint8_t)NRF_TWI0->RXD;
        if (i + 2 == count) {
            NRF_TWI0->SHORTS = TWI_SHORTS_BB_STOP;
        }
        if (i + 1 < count) {
            NRF_TWI0->TASKS_RESUME = 1;
        }
    }
    int stopped = twi_wait(&NRF_TWI0->EVENTS_STOPPED);
    NRF_TWI0->SHORTS = 0;
    return stopped;
}

static int has(uint8_t address, uint8_t reg, uint8_t id)
{
    uint8_t value = 0;
    return twi_read(address, reg, &value, 1) && value == id;
}

/* ---- the chips ---- */

static void detect(void)
{
    NRF_GPIO->PIN_CNF[PIN_SCL] = GPIO_PIN_CNF_DRIVE_S0D1;
    NRF_GPIO->PIN_CNF[PIN_SDA] = GPIO_PIN_CNF_DRIVE_S0D1;
    NRF_TWI0->PSELSCL = PIN_SCL;
    NRF_TWI0->PSELSDA = PIN_SDA;
    NRF_TWI0->FREQUENCY = TWI_FREQUENCY_K100;
    NRF_TWI0->ENABLE = TWI_ENABLE_Enabled;
    if (has(MMA8653_ADDRESS, MMA8653_WHO_AM_I, MMA8653_ID)) {
        accel_chip = MMA8653;
        (void)twi_write(MMA8653_ADDRESS, MMA8653_CTRL_REG1, 0);
        (void)twi_write(MMA8653_ADDRESS, MMA8653_XYZ_DATA_CFG, 0);    /* +-2 g */
        (void)twi_write(MMA8653_ADDRESS, MMA8653_CTRL_REG1, MMA8653_50HZ_ACTIVE);
    } else if (has(LSM303_A_ADDRESS, LSM303_A_WHO_AM_I, LSM303_A_ID)) {
        accel_chip = LSM303_A;
        (void)twi_write(LSM303_A_ADDRESS, LSM303_A_CTRL_REG1, LSM303_A_50HZ_XYZ);
        (void)twi_write(LSM303_A_ADDRESS, LSM303_A_CTRL_REG4, LSM303_A_BDU_2G);
    }
    if (has(MAG3110_ADDRESS, MAG3110_WHO_AM_I, MAG3110_ID)) {
        uint8_t mode = 0;
        mag_chip = MAG3110;
        (void)twi_write(MAG3110_ADDRESS, MAG3110_CTRL_REG1, 0);
        for (unsigned i = 0; i < CYB_WAIT_LIMIT / 1000UL; i++) {
            if (!twi_read(MAG3110_ADDRESS, MAG3110_SYSMOD, &mode, 1) || (mode & 3U) == 0) {
                break;          /* in standby */
            }
        }
        (void)twi_write(MAG3110_ADDRESS, MAG3110_CTRL_REG2, MAG3110_AUTO_RESET_RAW);
        (void)twi_write(MAG3110_ADDRESS, MAG3110_CTRL_REG1, MAG3110_20HZ_ACTIVE);
    } else if (has(LSM303_M_ADDRESS, LSM303_M_WHO_AM_I, LSM303_M_ID)) {
        mag_chip = LSM303_M;
        (void)twi_write(LSM303_M_ADDRESS, LSM303_M_CFG_REG_A, LSM303_M_50HZ);
        (void)twi_write(LSM303_M_ADDRESS, LSM303_M_CFG_REG_C, LSM303_M_DRDY);
    }
}

static int16_t little(const uint8_t *data)
{
    return (int16_t)(uint16_t)((uint16_t)data[0] | ((uint16_t)data[1] << 8));
}

static int16_t big(const uint8_t *data)
{
    return (int16_t)(uint16_t)(((uint16_t)data[0] << 8) | (uint16_t)data[1]);
}
#endif

/* The axes of the chips turned into those of MakeCode, as the DAL does */
static void read_accel(void)
{
    uint8_t data[2 * AXES];
#ifdef CYB_EMULATOR
    for (int i = 0; i < AXES; i++) {
        accel[i] = simulated_accel[i];
    }
    (void)data;
#else
    if (accel_chip == MMA8653 && twi_read(MMA8653_ADDRESS, MMA8653_OUT_X_MSB, data, sizeof(data))) {
        long x = (long)(big(&data[0]) >> MMA8653_SHIFT) * MG_PER_COUNT;
        long y = (long)(big(&data[2]) >> MMA8653_SHIFT) * MG_PER_COUNT;
        long z = (long)(big(&data[4]) >> MMA8653_SHIFT) * MG_PER_COUNT;
        accel[0] = -x;
        accel[1] = -y;
        accel[2] = z;
    } else if (accel_chip == LSM303_A &&
               twi_read(LSM303_A_ADDRESS, LSM303_A_OUT_X_L | AUTO_INCREMENT, data, sizeof(data))) {
        accel[0] = little(&data[0]) / LSM303_A_DIVIDER;
        accel[1] = -(little(&data[2]) / LSM303_A_DIVIDER);
        accel[2] = little(&data[4]) / LSM303_A_DIVIDER;
    }
#endif
}

static void read_mag(void)
{
    uint8_t data[2 * AXES];
    int read = 0;
#ifdef CYB_EMULATOR
    for (int i = 0; i < AXES; i++) {
        mag[i] = simulated_mag[i];
    }
    read = 1;
    (void)data;
#else
    if (mag_chip == MAG3110 && twi_read(MAG3110_ADDRESS, MAG3110_OUT_X_MSB, data, sizeof(data))) {
        mag[0] = -big(&data[2]) * MAG3110_NT;
        mag[1] = big(&data[0]) * MAG3110_NT;
        mag[2] = -big(&data[4]) * MAG3110_NT;
        read = 1;
    } else if (mag_chip == LSM303_M &&
               twi_read(LSM303_M_ADDRESS, LSM303_M_OUTX_L | AUTO_INCREMENT, data, sizeof(data))) {
        mag[0] = -little(&data[2]) * LSM303_M_NT;
        mag[1] = -little(&data[0]) * LSM303_M_NT;
        mag[2] = little(&data[4]) * LSM303_M_NT;
        read = 1;
    }
#endif
    if (!read) {
        return;
    }
    for (int i = 0; i < AXES; i++) {
        if (!mag_seen || mag[i] < mag_min[i]) {
            mag_min[i] = mag[i];
        }
        if (!mag_seen || mag[i] > mag_max[i]) {
            mag_max[i] = mag[i];
        }
    }
    mag_seen = 1;
}

/* ---- the gestures: the postures and the shake of the DAL ---- */

static int flip(long value, int *sign)
{
    if ((value < -SHAKE_LEVEL && *sign) || (value > SHAKE_LEVEL && !*sign)) {
        *sign = !*sign;
        return 1;
    }
    return 0;
}

static Posture posture(void)
{
    int detected = flip(accel[0], &shake.x) | flip(accel[1], &shake.y) |
                   flip(accel[2], &shake.z);
    if (detected && shake.count < SHAKE_COUNT) {
        shake.count++;
        if (shake.count == 1) {
            shake.timer = 0;
        }
        if (shake.count == SHAKE_COUNT) {
            shake.shaken = 1;
            shake.timer = 0;
            return SHAKE;
        }
    }
    if (shake.count > 0) {
        shake.timer++;
        if (shake.shaken && shake.timer >= SHAKE_RTX) {
            shake.shaken = 0;
            shake.timer = 0;
            shake.count = 0;
        } else if (!shake.shaken && shake.timer >= SHAKE_DAMPING) {
            shake.timer = 0;
            shake.count--;
        }
    }
    long force = accel[0] * accel[0] + accel[1] * accel[1] + accel[2] * accel[2];
    if (force < FREEFALL * FREEFALL) {
        return FREE_FALL;
    }
    if (accel[0] < -TILT) {
        return TILT_LEFT;
    }
    if (accel[0] > TILT) {
        return TILT_RIGHT;
    }
    if (accel[1] < -TILT) {
        return LOGO_DOWN;
    }
    if (accel[1] > TILT) {
        return LOGO_UP;
    }
    if (accel[2] < -TILT) {
        return FACE_UP;
    }
    if (accel[2] > TILT) {
        return FACE_DOWN;
    }
    return NONE;
}

static void gesture(void)
{
    Posture g = posture();
    if (g == SHAKE) {
        last = SHAKE;
        cyb_board_dispatch(GESTURE_SHAKE_SIG);
        return;
    }
    if (g == current) {
        if (sigma < POSTURE_DAMPING) {
            sigma++;
        }
    } else {
        current = g;
        sigma = 0;
    }
    if (current != last && sigma >= POSTURE_DAMPING) {
        last = current;
        if (last != NONE) {
            cyb_board_dispatch(gesture_signals[last]);
        }
    }
}

static int gestures_used(void)
{
    for (size_t i = 1; i < GESTURES; i++) {
        if (sm_signal_used(gesture_signals[i])) {
            return 1;
        }
    }
    return 0;
}

static void sample(void)
{
    if (accel_wanted) {
        read_accel();
        gesture();
    }
    if (mag_wanted) {
        read_mag();
    }
}

void cyb_motion_init(void)
{
#ifdef CYB_EMULATOR
    accel_chip = EMULATED;
    mag_chip = EMULATED;
#else
    detect();
#endif
    accel_wanted = gestures_used();
    last_sample = hal_time();
}

void cyb_motion_update(void)
{
    unsigned long now = hal_time();
    if (!accel_wanted && !mag_wanted) {
        last_sample = now;
        return;
    }
    if (now - last_sample > CATCH_UP * CYB_MOTION_PERIOD_MS) {
        last_sample = now - CATCH_UP * CYB_MOTION_PERIOD_MS;
    }
    while (now - last_sample >= CYB_MOTION_PERIOD_MS) {
        last_sample += CYB_MOTION_PERIOD_MS;
        sample();
    }
}

/* The first call starts the samples; the first value is read at once */
static void want_accel(void)
{
    if (!accel_wanted) {
        accel_wanted = 1;
        read_accel();
    }
}

int hal_accel_x(void)
{
    want_accel();
    return (int)accel[0];
}

int hal_accel_y(void)
{
    want_accel();
    return (int)accel[1];
}

int hal_accel_z(void)
{
    want_accel();
    return (int)accel[2];
}

int hal_accel_strength(void)
{
    want_accel();
    return (int)sqrtf((float)(accel[0] * accel[0] + accel[1] * accel[1] + accel[2] * accel[2]));
}

static float degrees(float radians)
{
    return radians * HALF_TURN / PI_F;
}

static float roll_radians(void)
{
    return atan2f((float)accel[0], (float)-accel[2]);
}

/* The full range pitch of the DAL */
static float pitch_radians(float roll)
{
    float pitch = atan2f((float)accel[1],
                         (float)accel[0] * sinf(roll) - (float)accel[2] * cosf(roll));
    if (accel[2] > 0) {
        float reference = pitch > 0.0f ? PI_F / 2.0f : -PI_F / 2.0f;
        pitch = reference + (reference - pitch);
    }
    return pitch;
}

int hal_pitch(void)
{
    want_accel();
    return (int)degrees(pitch_radians(roll_radians()));
}

int hal_roll(void)
{
    want_accel();
    return (int)degrees(roll_radians());
}

int hal_compass_calibrated(void)
{
    if (!mag_wanted) {
        mag_wanted = 1;
        read_mag();
    }
    if (!mag_seen) {
        return 0;
    }
    for (int i = 0; i < AXES; i++) {
        if (mag_max[i] - mag_min[i] < CYB_COMPASS_SPAN_NT) {
            return 0;
        }
    }
    return 1;
}

void hal_compass_reset(void)
{
    mag_seen = 0;
}

int hal_compass_heading(void)
{
    want_accel();
    if (!hal_compass_calibrated()) {
        return -1;
    }
    float m[AXES];
    for (int i = 0; i < AXES; i++) {
        /* the hard iron offset off, the axes of one scale */
        float centre = (float)(mag_max[i] + mag_min[i]) / 2.0f;
        float half = (float)(mag_max[i] - mag_min[i]) / 2.0f;
        m[i] = ((float)mag[i] - centre) / half;
    }
    float phi = roll_radians();
    float theta = pitch_radians(phi);
    float bearing = degrees(atan2f(m[0] * cosf(theta) + m[1] * sinf(theta) * sinf(phi) +
                                   m[2] * sinf(theta) * cosf(phi),
                                   m[2] * sinf(phi) - m[1] * cosf(phi)));
    bearing = RIGHT_ANGLE - bearing;
    if (bearing < 0.0f) {
        bearing += DEGREES_PER_TURN;
    }
    int heading = (int)bearing;
    return heading >= (int)DEGREES_PER_TURN ? 0 : heading;
}

const char *hal_motion_chip(void)
{
    if (accel_chip == EMULATED) {
        return "emulator";
    }
    if (accel_chip == LSM303_A) {
        return "LSM303AGR";
    }
    if (accel_chip == MMA8653) {
        return mag_chip == MAG3110 ? "MMA8653+MAG3110" : "MMA8653";
    }
    return "none";
}
