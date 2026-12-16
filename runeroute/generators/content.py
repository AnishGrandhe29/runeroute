"""Hand-authored story fragments the template generator combines.

Each theme has independent pools; quests are built by picking one item from
each pool (plus N complications), so variety grows multiplicatively:
6 givers x 6 objectives x 6 locations x 6 antagonists x C(7, k) complications
x 36 titles gives tens of thousands of distinct quests per theme and tier.

Fragments are written to slot into fixed sentence shapes:
  "{giver} asks the party to {objective} {location}."
  "Standing in the way is {threat} {antagonist}."
  "At the climax, the party must defeat the dragon: {dragon}."  (tier 3+)
"""

from __future__ import annotations

from dataclasses import dataclass

from runeroute.domain import Theme


@dataclass(frozen=True)
class ThemeContent:
    givers: tuple[str, ...]
    objectives: tuple[str, ...]
    locations: tuple[str, ...]
    antagonists: tuple[str, ...]
    complications: tuple[str, ...]
    title_adjectives: tuple[str, ...]
    title_nouns: tuple[str, ...]
    dragon: str  # the climactic foe for tier 3+ quests
    tone: str  # mood guidance for LLM generators


THEME_CONTENT: dict[Theme, ThemeContent] = {
    Theme.FOREST: ThemeContent(
        givers=(
            "A moss-cloaked druid named Elowen",
            "The anxious reeve of Thornbury",
            "A talking stag with a broken antler",
            "A guild of reclusive herbalists",
            "An elven ranger nursing a poisoned wound",
            "A woodcutter's daughter who saw something in the trees",
        ),
        objectives=(
            "recover the stolen Heartseed",
            "rescue a band of missing foragers",
            "cleanse a spreading blight",
            "escort a sacred sapling to its new grove",
            "end a feud between dryads and settlers",
            "find the source of the singing that lures travellers away",
        ),
        locations=(
            "deep within the Whispering Thicket",
            "beneath the roots of the Elder Oak",
            "across the fog-choked Mirelight Bog",
            "at the heart of a ring of standing stones",
            "high in the canopy village of Leafhollow",
            "along the overgrown King's Old Road",
        ),
        antagonists=(
            "pack of shadow-wolves led by a pale alpha",
            "witch who trades in stolen names",
            "treant driven mad by rot",
            "band of poachers armed with cursed iron",
            "swarm of fey that feed on laughter",
            "druid who believes the forest must devour the towns",
        ),
        complications=(
            "the paths rearrange themselves after dusk",
            "a rival adventuring party wants the prize for themselves",
            "the quest-giver is hiding a guilty secret",
            "the forest's spirits demand a toll for every life taken",
            "a sudden wildfire threatens to cut off the way out",
            "one of the missing is not what they appear to be",
            "every night spent in the woods steals a memory",
        ),
        title_adjectives=("Verdant", "Thorned", "Silent", "Hollow", "Emerald", "Tangled"),
        title_nouns=("Grove", "Root", "Bough", "Hunt", "Wildwood", "Seed"),
        dragon="an ancient moss-scaled wyrm coiled around the oldest tree",
        tone="Old-growth wonder with an undercurrent of menace: fey bargains, ancient trees that remember, the wild pushing back against settlers.",
    ),
    Theme.HAUNTED: ThemeContent(
        givers=(
            "A trembling caretaker who no longer sleeps",
            "The widowed lady of Ashcombe Manor",
            "A ghost who insists they were murdered",
            "A disgraced exorcist seeking redemption",
            "The village priest, clutching a cracked holy symbol",
            "A child who draws pictures of people no one else can see",
        ),
        objectives=(
            "lay a restless spirit to rest",
            "retrieve a cursed portrait before it claims another soul",
            "uncover who sealed the family crypt from the inside",
            "break the curse that stops every clock at midnight",
            "rescue a medium trapped between worlds",
            "destroy a heart that still beats under the floorboards",
        ),
        locations=(
            "inside the abandoned Ravenmoor Asylum",
            "within the flooded catacombs beneath the chapel",
            "in the halls of a manor that is larger inside than out",
            "at a lighthouse whose keeper died a century ago",
            "among the leaning stones of Gallows Hill",
            "aboard a ghost train that runs only on moonless nights",
        ),
        antagonists=(
            "banshee whose wail stops hearts",
            "possessed doll that wears its victims' faces",
            "lich hiding in plain sight as the butler",
            "coven of spectres bound to a single bloodline",
            "shadow that mimics whoever looks at it",
            "vengeful poltergeist that hurls the very walls",
        ),
        complications=(
            "the dead can only be seen in reflections",
            "one of the party begins to hear their own name whispered",
            "the house locks every door once the party enters",
            "time loops back an hour whenever someone dies",
            "the townsfolk believe the party caused the haunting",
            "the spirit can only be freed by finishing its unfinished business",
            "every candle lit draws something hungry closer",
        ),
        title_adjectives=("Whispering", "Pale", "Forsaken", "Crimson", "Restless", "Hollow"),
        title_nouns=("Manor", "Vigil", "Lament", "Requiem", "Shroud", "Echo"),
        dragon="a skeletal dracolich that haunts the family vault",
        tone="Gothic dread and slow-burn mystery: grief, buried family secrets, the dead who want something, more suspense than gore.",
    ),
    Theme.DESERT: ThemeContent(
        givers=(
            "A sun-scarred caravan master",
            "The oracle of the Glass Oasis",
            "A djinn bound to a chipped brass lamp",
            "A nomad elder whose tribe has vanished",
            "A tomb-robber with a map and a bad cough",
            "The vizier of Sahrim, speaking in riddles",
        ),
        objectives=(
            "recover the Sunstone from a buried temple",
            "guide a dying caravan to safety",
            "free a city from a decades-long drought",
            "return a stolen relic to its sleeping pharaoh",
            "track down a sandstorm that moves like a living thing",
            "map the lost road to the City of Brass",
        ),
        locations=(
            "beneath the shifting Dunes of Qarim",
            "inside a pyramid that sank beneath the sand",
            "at the edge of the Salt Wastes",
            "within a mirage city that exists only at noon",
            "in the canyon maze of the Red Teeth",
            "around the last true oasis in the Ember Sea",
        ),
        antagonists=(
            "mummy-king who wakes when the stars align",
            "sand wyrm the size of a river",
            "cult of the Scorpion Queen",
            "efreet who grants wishes cruelly",
            "warlord whose raiders ride giant beetles",
            "sphinx whose riddles kill those who fail them",
        ),
        complications=(
            "water runs out a day sooner than planned",
            "the map was forged by someone who wants the party dead",
            "a deadly sandstorm buries the only known route",
            "the relic is cursed and whispers to its bearer",
            "a guide in the party is secretly working for the enemy",
            "the heat makes metal armour unbearable by day",
            "the temple's traps reset each time the sun moves",
        ),
        title_adjectives=("Scorched", "Golden", "Buried", "Burning", "Shifting", "Forgotten"),
        title_nouns=("Dune", "Sands", "Oasis", "Tomb", "Mirage", "Sun"),
        dragon="a sand-scaled desert dragon that sleeps beneath the dunes",
        tone="Sun-bleached grandeur and scarcity: lost empires, buried tombs, water as currency, mirages that lie.",
    ),
    Theme.COASTAL: ThemeContent(
        givers=(
            "A one-eyed harbourmaster",
            "A mermaid tangled in a fisherman's net",
            "The governor of the free port of Saltreach",
            "A smuggler who owes the wrong people",
            "A lighthouse keeper's apprentice",
            "A sea-witch offering a fair bargain, for once",
        ),
        objectives=(
            "recover a sunken treasure chest",
            "rescue sailors taken by a phantom ship",
            "relight the beacon before the storm fleet arrives",
            "negotiate a truce between merfolk and whalers",
            "find out why the tides have stopped",
            "steal back a royal charter from a pirate fortress",
        ),
        locations=(
            "beneath the waves of Wrecker's Bay",
            "on the cliffs of the Gull's Teeth",
            "inside a smuggler's cave that floods at high tide",
            "aboard a drifting ghost galleon",
            "within a coral palace under the reef",
            "on a storm-wracked island that appears on no chart",
        ),
        antagonists=(
            "kraken that answers to a drowned god",
            "pirate captain who cannot die at sea",
            "school of sahuagin raiders",
            "siren whose song turns crews on each other",
            "corrupt admiral with a navy at his back",
            "sea hag who collects sailors' voices",
        ),
        complications=(
            "a hurricane is due in three days",
            "the ship's crew is on the verge of mutiny",
            "the treasure is cursed and the dead come for it",
            "the navy has orders to sink anyone near the wreck",
            "breathing magic runs out faster the deeper you go",
            "a stowaway carries a message that changes everything",
            "the tide traps the party in the caves for hours",
        ),
        title_adjectives=("Drowned", "Salt-Stained", "Sunken", "Stormbound", "Tidal", "Black"),
        title_nouns=("Tide", "Wreck", "Harbour", "Reef", "Voyage", "Deep"),
        dragon="a storm-breathing sea dragon from the deep trenches",
        tone="Salt, storms and swashbuckling: pirates and merfolk, shifting loyalties, the sea as both treasure and threat.",
    ),
    Theme.FROZEN: ThemeContent(
        givers=(
            "A frostbitten jarl with a frozen beard",
            "A shaman who reads the northern lights",
            "A yeti who speaks the common tongue haltingly",
            "The last survivor of a lost expedition",
            "A trader selling furs and rumours",
            "An ice-witch weary of her endless winter",
        ),
        objectives=(
            "recover the Heart of Winter from a glacier",
            "rescue a stranded expedition before the long night",
            "end a winter that has lasted three years",
            "slay the beast stalking the mountain passes",
            "deliver medicine to an isolated village",
            "uncover what lies frozen beneath the ice lake",
        ),
        locations=(
            "atop the windswept Frostfang Peaks",
            "inside a glacier riddled with blue-lit caverns",
            "across the cracking ice of Lake Skarn",
            "in the ruined dwarven hold of Khaz Dumor",
            "at a lonely outpost on the edge of the tundra",
            "beneath the aurora at the top of the world",
        ),
        antagonists=(
            "ice troll warlord who hoards the last of the firewood",
            "frost giant chieftain and his war band",
            "pack of winter wolves with glowing eyes",
            "wendigo that wears a friendly face",
            "cult that worships an eternal winter",
            "ice elemental awakened by miners",
        ),
        complications=(
            "a blizzard cuts visibility to an arm's length",
            "avalanches are triggered by loud noises",
            "supplies freeze solid and rations run short",
            "the ice cracks under too much weight",
            "a member of the expedition is slowly turning to ice",
            "the long night begins and the sun will not rise for weeks",
            "fire magic fails in the deepest cold",
        ),
        title_adjectives=("Frozen", "Silver", "Endless", "Bitter", "Shattered", "Pale"),
        title_nouns=("Winter", "Peak", "Frost", "Glacier", "Night", "Crown"),
        dragon="a white dragon brooding atop the highest glacier",
        tone="Bitter survival and isolation: endless winter, dwindling supplies, ancient things sleeping under the ice.",
    ),
}
