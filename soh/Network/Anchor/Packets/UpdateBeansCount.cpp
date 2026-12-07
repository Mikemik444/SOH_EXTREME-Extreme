#include <nlohmann/json.hpp>

#include "soh/Network/Anchor/Anchor.h"
#include "soh/Network/Archipelago/ArchipelagoClient.h"

extern "C" {
#include "macros.h"
}

/**
 * UPDATE_BEANS_COUNT
 *
 * Keeps the client's bean count in sync as they buy/use them
 */

void Anchor::SendPacket_UpdateBeansCount() {
    // AP item receipt is authoritative. Do not overwrite an AP player's
    // local bean inventory from another Anchor client.
    if (ArchipelagoClient::GetInstance().IsCurrentSaveArchipelago() ||
        !IsSaveLoaded() || !roomState.syncItemsAndFlags) {
        return;
    }

    nlohmann::json payload;
    payload["type"] = UPDATE_BEANS_COUNT;
    payload["targetTeamId"] = CVarGetString(CVAR_REMOTE_ANCHOR("TeamId"), "default");
    payload["addToQueue"] = true;
    payload["amount"] = AMMO(ITEM_BEAN);
    payload["amountBought"] = BEANS_BOUGHT;

    SendJsonToRemote(payload);
}

void Anchor::HandlePacket_UpdateBeansCount(nlohmann::json payload) {
    // AP item receipt is authoritative. Do not overwrite an AP player's
    // local bean inventory from another Anchor client.
    if (ArchipelagoClient::GetInstance().IsCurrentSaveArchipelago() ||
        !IsSaveLoaded() || !roomState.syncItemsAndFlags) {
        return;
    }

    AMMO(ITEM_BEAN) = payload.at("amount").get<s8>();
    BEANS_BOUGHT = payload.at("amountBought").get<s8>();
}
