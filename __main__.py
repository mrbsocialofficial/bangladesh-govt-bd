#!/usr/bin/env python3
"""
Entrypoint for JitunBD demo
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jitunbd import main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nJitunBD থেকে বের হচ্ছেন।")
        sys.exit(0)
