import math
import string
from BaseClasses import Item, MultiWorld, Tutorial
from worlds.AutoWorld import WebWorld, World
from worlds.dome_keeper.Rules import get_unlocks_without_starting, set_every_rules
from .Items import (
    all_items,
    generate_engineer_upgrades,
    generate_assessor_upgrades,
    generate_infiltrator_upgrades,
    generate_beastmaster_upgrades,
    generate_item,
    generate_laser_upgrades,
    generate_sword_upgrades,
    generate_artillery_upgrades,
    generate_tesla_upgrades,
    generate_repellent_upgrades,
    generate_shield_upgrades,
    generate_orchard_upgrades,
    generate_droneyard_upgrades,
    generate_layers_upgrades,
    generate_keys,
    generate_iron_upgrades,
    generate_traps,
    generate_water_upgrades,
    generate_cobalt_upgrades,
    generate_iron_rewards,
    generate_water_rewards,
    generate_cobalt_rewards,
    generate_mining_strength_rewards,
    generate_movement_speed_rewards,
    item_filler_iron,
    ItemDataCode,
    get_item_name_groups
)
from .Options import Dome, DomeKeeperOptions, Keeper, DomeGadget, ProgressionType, HaveDLC, MapSize
from .Option_Groups import dk_option_groups
from .Locations import generate_locations_data, get_non_switch_location_count, get_location_name_groups
from .Regions import create_every_regions
from .Presets import dk_options_presets
from .Utils import ASSIGNMENTS_AMOUNT, ASSIGNMENTS_AMOUNT_WITH_DLC

TOTAL_GA_LOCATIONS = ASSIGNMENTS_AMOUNT * 4  # regular + challenge + 2 treasures
TOTAL_GA_UNLOCKS = ASSIGNMENTS_AMOUNT - 1    # one assignment starts unlocked
TOTAL_RESOURCES_GA = TOTAL_GA_LOCATIONS - TOTAL_GA_UNLOCKS

TOTAL_GA_LOCATIONS_DLC = ASSIGNMENTS_AMOUNT_WITH_DLC * 4  # regular + challenge + 2 treasures
TOTAL_GA_UNLOCKS_DLC = ASSIGNMENTS_AMOUNT_WITH_DLC - 1    # one assignment starts unlocked
TOTAL_RESOURCES_GA_DLC = TOTAL_GA_LOCATIONS_DLC - TOTAL_GA_UNLOCKS_DLC

class DomeKeeperWeb(WebWorld):
    options_presets = dk_options_presets
    option_groups = dk_option_groups
    setup_en = Tutorial(
        "Multiworld Setup Guide",
        "A guide to setting up Dome Keeper for Archipelago.",
        "English",
        "dome_keeper_en.md",
        "dome_keeper/en",
        ["Arrcival"]
    )

    tutorials = [setup_en]

class DomeKeeperWorld(World):
    """Dome Keeper is a roguelike/mining game where you need to dig up a relic while defending waves of enemies."""

    game = "Dome Keeper"  # name of the game/world
    options_dataclass = DomeKeeperOptions
    options: DomeKeeperOptions
    item_name_to_id = {itemDataCode.name: itemDataCode.code for itemDataCode in all_items}
    location_name_to_id = {location.name: location.code for location in generate_locations_data()}
    topology_present = True
    web = DomeKeeperWeb()
    required_client_version = (0, 6, 8)

    base_id = 4242000

    items_by_name: dict[str, ItemDataCode]
    switches_per_layer: list[int]
    goal_items: list[str]

    location_name_groups = get_location_name_groups()
    item_name_groups = get_item_name_groups()

    def __init__(self, multiworld: MultiWorld, player: int):
        super().__init__(multiworld, player)
        self.items_by_name = {item.name: item for item in all_items}
        self.switches_per_layer = []
        self.goal_items = []

    def set_rules(self):
        set_every_rules(self, self.player)

    def get_starting_assignment_index(self) -> int:
        starting_assignment = self.options.first_assignment.value
        if self.options.have_dlc.value == HaveDLC.option_false and starting_assignment >= ASSIGNMENTS_AMOUNT:
            # shouldn't occur, mismatch, assignment selected is DLC
            return 0
        return starting_assignment

    def generate_early(self):
        if self.options.progression_type.value == ProgressionType.option_Guild_Assignments:
            has_dlc = self.options.have_dlc.value
            unlocks: list[Item] = get_unlocks_without_starting(self.player, self.get_starting_assignment_index(), has_dlc)
            self.goal_items += [item.name for item in unlocks]
            return

        # progression items to unlock layers
        layers_unlock_amount = self.get_layers_amount_from_options() - 1
        self.goal_items += [item.name for item in generate_layers_upgrades(self.player, layers_unlock_amount)]

        item_count = len(self._build_item_pool())
        layers_amount = self.get_layers_amount_from_options()
        
        non_switch_location_count = get_non_switch_location_count(layers_amount)
        switches_amount = max(0, item_count - non_switch_location_count)
        self.switches_per_layer = generate_switches_per_layer(switches_amount, layers_amount)

    def _build_item_pool(self) -> list[Item]:
        pool: list[Item] = []
        pool += generate_traps(self.player, self.options.trap_wave.value)

        # Async items
        if self.options.progression_type.value == ProgressionType.option_Guild_Assignments:
            has_dlc = self.options.have_dlc.value
            unlocks = get_unlocks_without_starting(self.player, self.get_starting_assignment_index(), has_dlc)
            pool += unlocks

            iron_amount = TOTAL_RESOURCES_GA_DLC if has_dlc else TOTAL_RESOURCES_GA

            iron_amount -= self.options.starting_water.value 
            iron_amount -= self.options.starting_cobalt.value 
            iron_amount -= self.options.trap_wave.value
            iron_amount -= self.options.mining_strength_amount.value
            iron_amount -= self.options.movement_speed_amount.value
            pool += generate_iron_rewards(self.player, iron_amount)
            pool += generate_water_rewards(self.player, self.options.starting_water.value)
            pool += generate_cobalt_rewards(self.player, self.options.starting_cobalt.value)
            pool += generate_mining_strength_rewards(self.player, self.options.mining_strength_amount.value)
            pool += generate_movement_speed_rewards(self.player, self.options.movement_speed_amount.value)
            return pool

        # Sync items
        keeper_value = self.get_keeper()

        if keeper_value == Keeper.option_Engineer:
            pool += generate_engineer_upgrades(self.player, self.options.drill_upgrades.value)
        if keeper_value == Keeper.option_Assessor:
            pool += generate_assessor_upgrades(self.player, self.options.kinetic_spheres.value, self.options.sphere_lifetime.value)
        if keeper_value == Keeper.option_Infiltrator:
            pool += generate_infiltrator_upgrades(self.player, self.options.kunai_upgrades.value)
        if keeper_value == Keeper.option_Beastmaster:
            pool += generate_beastmaster_upgrades(self.player, self.options.beastmaster_mining_amount.value, self.options.catgoblins_amount.value)

        if self.options.dome.value == Dome.option_Laser:
            pool += generate_laser_upgrades(self.player)
        if self.options.dome.value == Dome.option_Sword:
            pool += generate_sword_upgrades(self.player)
        if self.options.dome.value == Dome.option_Artillery:
            pool += generate_artillery_upgrades(self.player)
        if self.options.dome.value == Dome.option_Tesla:
            pool += generate_tesla_upgrades(self.player)

        if self.options.dome_gadget.value == DomeGadget.option_Orchard:
            pool += generate_orchard_upgrades(self.player)
        if self.options.dome_gadget.value == DomeGadget.option_Repellent:
            pool += generate_repellent_upgrades(self.player)
        if self.options.dome_gadget.value == DomeGadget.option_Shield:
            pool += generate_shield_upgrades(self.player)
        if self.options.dome_gadget.value == DomeGadget.option_Droneyard:
            pool += generate_droneyard_upgrades(self.player, self.options.droneyard_drones.value)

        layers_amount = self.get_layers_amount_from_options()
        layers_unlock_amount = layers_amount - 1
        pool += generate_layers_upgrades(self.player, layers_unlock_amount)
        pool += generate_keys(self.player, layers_amount)

        pool += generate_cobalt_upgrades(self.player, self.options.extra_cobalt.value)
        pool += generate_water_upgrades(self.player, self.options.extra_water.value)
        pool += generate_iron_upgrades(self.player, self.options.extra_iron.value)
        return pool

    def get_keeper(self) -> int:
        keeper_value = self.options.keeper.value
        if keeper_value == Keeper.option_Infiltrator or keeper_value == Keeper.option_Beastmaster:
            if self.options.have_dlc.value == HaveDLC.option_false:
                keeper_value = Keeper.option_Engineer if keeper_value == Keeper.option_Infiltrator else Keeper.option_Assessor
        return keeper_value

    def get_layers_amount_from_options(self) -> int:
        if self.options.map_size.value == MapSize.option_Small:
            return 3
        if self.options.map_size.value == MapSize.option_Medium:
            return 4
        if self.options.map_size.value == MapSize.option_Large:
            return 6
        return 7

    def create_items(self):
        self.multiworld.itempool += self._build_item_pool()

    def create_item(self, name: str) -> Item:
        item_data = self.items_by_name.get(name, item_filler_iron)
        return generate_item(self.player, item_data)
        
    def create_regions(self):
        create_every_regions(self)

    def fill_slot_data(self) -> dict[str, str | int | list[int]]:
        return {
            "seed": "".join(self.random.choice(string.digits) for _ in range(8)),
            "keeper": self.get_keeper(),
            "dome": self.options.dome.value,
            "domeGadget": self.options.dome_gadget.value,
            "mapSize": self.options.map_size.value,
            "difficulty": self.options.difficulty.value,
            "deathLink": self.options.death_link.value,
            "switchesPerLayer": self.switches_per_layer,
            "drillUpgrades": self.options.drill_upgrades.value,
            "kineticSpheres": self.options.kinetic_spheres.value,
            "sphereLifetime": self.options.sphere_lifetime.value,
            "kunaiUpgrades": self.options.kunai_upgrades.value,
            "beastmasterMiningUpgrades": self.options.beastmaster_mining_amount.value,
            "catgoblinsAmount": self.options.catgoblins_amount.value,
            "dronesAmount": self.options.droneyard_drones.value,
            "progressionType": self.options.progression_type.value,
            "miningEverything": self.options.mining_everything.value,
            "assignmentsAmount": self.options.assignment_amount.value,
            "startingGA": self.get_starting_assignment_index(),
            "defaultMining": self.options.default_mining_strength.value,
            "miningBonus": self.options.mining_strength_value.value,
            "defaultMovement": self.options.default_movement_speed.value,
            "movementBonus": self.options.movement_speed_value.value,
            "challengeMode": self.options.challenge_mode.value,
            "relicDeath": self.options.relic_death.value,
            "clearingSendsCheck": self.options.clear_sends_treasure.value,
        }

    def get_filler_item_name(self) -> str:
        return item_filler_iron.name

def generate_switches_per_layer(switchesAmount: int, layers: int) -> list[int]:
    # Splits evenly switches per layers avaible
    max_value = math.floor(switchesAmount / layers)
    remaining = switchesAmount % layers
    result = [max_value] * layers
    for i in range(remaining):
        result[i] += 1

    return result
