"""Conservative display taxonomy; raw Amazon metadata is never rewritten."""

from enum import Enum


class CatalogGroup(str, Enum):
    switch = "switch"
    playstation = "playstation"
    xbox = "xbox"
    pc = "pc"
    controllers = "controllers"
    headsets = "headsets"
    keyboard_mouse = "keyboard_mouse"
    vr = "vr"
    retro = "retro"


GROUP_TITLES = {
    "switch": "Game Nintendo Switch", "playstation": "Game PlayStation",
    "xbox": "Game Xbox", "pc": "Game PC", "controllers": "Tay cầm chơi game",
    "headsets": "Tai nghe gaming", "keyboard_mouse": "Bàn phím và chuột gaming",
    "vr": "Thiết bị và phụ kiện VR", "retro": "Game hệ máy cũ",
}
