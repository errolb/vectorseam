#ifndef VECTORSEAM_LORA_H
#define VECTORSEAM_LORA_H

#include <stdint.h>
#include <stdbool.h>
#include "vectorseam_wearable.h"

/* VectorSeam RFC-0002: 16-Byte Zero-Write LoRa / Sub-GHz Wire Packet
 * Fits inside a single SF12 LoRa payload with minimal airtime (< 1.2s at SF12, < 50ms at SF7).
 * Uses 16-bit fixed-point quantization (mm / unit-vector Q14) to avoid 48-byte float bloat.
 */

#define VS_LORA_MAGIC 0x5653  /* "VS" */

/* Packet types */
#define VS_PKT_TRAJECTORY_V  0x01  /* Broadcast latent trajectory v */
#define VS_PKT_VECTORPOINT   0x02  /* Crystallized 0D VectorPoint p in (v ^ s) */
#define VS_PKT_OBSERVER_S    0x03  /* Active observer ray s */

typedef struct __attribute__((packed)) {
    uint16_t magic;        /* 2B: 0x5653 ("VS") */
    uint8_t  type_flags;   /* 1B: [7:4] pkt_type | [3:0] lambda_q4 (0..15 -> 0.0..1.0) */
    uint8_t  node_id;      /* 1B: Sender wearable/beacon ID */
    int16_t  ox_mm;        /* 2B: Origin X in millimeters (-32.7m to +32.7m) */
    int16_t  oy_mm;        /* 2B: Origin Y in millimeters */
    int16_t  oz_mm;        /* 2B: Origin Z in millimeters */
    int16_t  dx_q14;       /* 2B: Unit dir X * 16384 (or Phi_q14 for VectorPoint) */
    int16_t  dy_q14;       /* 2B: Unit dir Y * 16384 */
    uint16_t len_mm;       /* 2B: Trajectory length in mm (dz reconstructed via unit norm) */
} vs_lora_packet_t;        /* Total: exactly 16 bytes */

/* Pack a float trajectory v into 16 bytes for LoRa TX */
static inline void vs_lora_pack_trajectory(
    const vs_trajectory_v_t *v,
    uint8_t node_id,
    float lambda_eff,
    vs_lora_packet_t *pkt
) {
    uint8_t l_q4 = (uint8_t)(lambda_eff * 15.0f + 0.5f);
    if (l_q4 > 15) l_q4 = 15;

    pkt->magic      = VS_LORA_MAGIC;
    pkt->type_flags = (VS_PKT_TRAJECTORY_V << 4) | (l_q4 & 0x0F);
    pkt->node_id    = node_id;
    pkt->ox_mm      = (int16_t)(v->origin.x * 1000.0f);
    pkt->oy_mm      = (int16_t)(v->origin.y * 1000.0f);
    pkt->oz_mm      = (int16_t)(v->origin.z * 1000.0f);
    pkt->dx_q14     = (int16_t)(v->dir.x * 16384.0f);
    pkt->dy_q14     = (int16_t)(v->dir.y * 16384.0f);
    pkt->len_mm     = (uint16_t)(v->max_len * 1000.0f);
}

/* Ingress Zero-Write Gate: inspect 16B LoRa RX buffer BEFORE heap allocation */
static inline bool vs_lora_ingress_filter(
    const uint8_t *rx_buf,
    uint8_t rx_len,
    const vs_observer_s_t *local_s,
    const vs_config_t *cfg,
    float temp_c,
    vs_wearable_state_t *out_state
) {
    if (rx_len != sizeof(vs_lora_packet_t)) return false;

    const vs_lora_packet_t *pkt = (const vs_lora_packet_t *)rx_buf;
    if (pkt->magic != VS_LORA_MAGIC) return false;

    float lambda_rx = (float)(pkt->type_flags & 0x0F) / 15.0f;
    float dx = (float)pkt->dx_q14 / 16384.0f;
    float dy = (float)pkt->dy_q14 / 16384.0f;
    float dz_sq = 1.0f - (dx * dx + dy * dy);
    float dz = (dz_sq > 0.0f) ? sqrtf(dz_sq) : 0.0f;

    vs_trajectory_v_t v = {
        .origin  = { pkt->ox_mm * 0.001f, pkt->oy_mm * 0.001f, pkt->oz_mm * 0.001f },
        .dir     = { dx, dy, dz },
        .max_len = pkt->len_mm * 0.001f
    };

    /* Run deterministic gate check: drops out-of-cone packets with 0 heap writes */
    vs_wearable_step(&v, local_s, cfg, temp_c, lambda_rx, out_state);
    return out_state->active;
}

#endif /* VECTORSEAM_LORA_H */

