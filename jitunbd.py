#!/usr/bin/env python3
"""JitunBD demo command-line interface."""

import argparse

CAMPAIGNS = [
    ("বিগ ক্যাশ জ্যাকপট", "ক্যাশ", "৫০,০০০ টাকা", "৩,৬০২"),
    ("স্মার্টফোন উইকেন্ড", "ফোন", "৫টি স্মার্টফোন", "২,১৮৮"),
    ("শপিং ভাউচার মেলা", "ভাউচার", "১,০০০ টাকার ভাউচার", "১,৫১২"),
]


def build_parser():
    parser = argparse.ArgumentParser(
        prog="jitunbd",
        description="JitunBD giveaway ডেমো তথ্য দেখান",
    )
    parser.add_argument("-l", "--list", action="store_true", help="চলমান ক্যাম্পেইন দেখুন")
    parser.add_argument("-a", "--about", action="store_true", help="প্রকল্পের তথ্য দেখুন")
    parser.add_argument("-w", "--web", action="store_true", help="ওয়েবসাইট চালানোর নির্দেশনা দেখুন")
    return parser


def show_campaigns():
    print("\nJitunBD - চলমান ডেমো গিভঅ্যাওয়ে")
    print("-" * 72)
    print(f"{'নাম':28} {'ক্যাটাগরি':12} {'পুরস্কার':20} {'অংশগ্রহণ'}")
    print("-" * 72)
    for name, category, reward, entries in CAMPAIGNS:
        print(f"{name:28} {category:12} {reward:20} {entries}")


def show_about():
    print("\nJitunBD")
    print("বাংলাদেশি giveaway ওয়েবসাইটের ডেমো")
    print("এই সংস্করণে কোনো বাস্তব অর্থ, বিজয়ী নির্বাচন বা পুরস্কার বিতরণ করা হয় না।")


def show_web():
    print("\npython3 -m http.server 4173")
    print("তারপর ব্রাউজারে http://localhost:4173 খুলুন")


def main():
    args = build_parser().parse_args()
    if args.list:
        show_campaigns()
    elif args.about:
        show_about()
    elif args.web:
        show_web()
    else:
        print("\nJitunBD")
        print("--list   চলমান ডেমো")
        print("--about  প্রকল্পের তথ্য")
        print("--web    ওয়েবসাইট চালান")


if __name__ == "__main__":
    main()
