#pragma once
#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif
int Medallion_Request(int quest);
int Medallion_Run(void);
bool Medallion_Thawed(void);
bool Medallion_Hidden(void);
bool Medallion_UseBlueWarp(int scene);
bool Medallion_PowersEnabled(void);
#ifdef __cplusplus
}
#endif
