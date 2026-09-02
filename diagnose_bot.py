#!/usr/bin/env python3
"""
Diagnostic script to test bot startup without Telegram connection.
Tests:
1. Environment variable loading
2. Database initialization
3. Handler registration
4. Application building
"""

import sys
import os
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

def test_environment():
    """Test environment variable loading."""
    print("\n=== TEST 1: Environment Variables ===")
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if token:
        print(f"✓ TELEGRAM_BOT_TOKEN found: {token[:10]}...{token[-5:]}")
        return True
    else:
        print("✗ TELEGRAM_BOT_TOKEN not found")
        print("  Available environment variables:")
        for key in os.environ.keys():
            if 'TOKEN' in key or 'TELEGRAM' in key:
                print(f"    - {key}")
        print("\nTo set token, run:")
        print("  export TELEGRAM_BOT_TOKEN='your-bot-token'")
        return False

def test_database_import():
    """Test database module import."""
    print("\n=== TEST 2: Database Module Import ===")
    try:
        from database import QuestionDatabase, SAMPLE_QUESTIONS
        print(f"✓ Database module imported")
        print(f"  - Sample questions: {len(SAMPLE_QUESTIONS)}")
        
        # Test database initialization
        db = QuestionDatabase()
        db.initialize()
        print(f"✓ Database initialized")
        
        # Test basic queries
        chapters = db.get_chapters("Physics")
        print(f"✓ Database queries work: Physics has {len(chapters)} chapters")
        
        return True
    except Exception as e:
        print(f"✗ Database error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_handlers_import():
    """Test handler and telegram imports."""
    print("\n=== TEST 3: Telegram & Handler Imports ===")
    try:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
        print("✓ Telegram imports successful")
        
        from telegram.ext import (
            Application,
            CallbackQueryHandler,
            CommandHandler,
            ContextTypes,
        )
        print("✓ Telegram.ext imports successful")
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        print("\nTo install telegram-bot:")
        print("  pip install python-telegram-bot>=22.8")
        return False

def test_application_building():
    """Test building Application without token."""
    print("\n=== TEST 4: Application Building (No Token) ===")
    try:
        from telegram.ext import Application, CommandHandler
        
        # Build with dummy token (won't connect to Telegram)
        app = Application.builder().token("DUMMY_TOKEN_12345:ABCDEFG").build()
        print("✓ Application builder works")
        
        # Mock handler function
        async def dummy_handler(update, context):
            pass
        
        # Test handler registration
        app.add_handler(CommandHandler("start", dummy_handler))
        print("✓ Handler registration works")
        
        return True
    except Exception as e:
        print(f"✗ Application building error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_main_v2_import():
    """Test importing main_v2 module (but not running it)."""
    print("\n=== TEST 5: main_v2 Module Import ===")
    try:
        # Import without running main()
        import importlib.util
        spec = importlib.util.spec_from_file_location("main_v2", "main_v2.py")
        main_v2 = importlib.util.module_from_spec(spec)
        
        print("✓ main_v2 module file found")
        
        # Try to load it
        try:
            spec.loader.exec_module(main_v2)
            print("✓ main_v2 module loads without errors")
            
            # Check for required functions
            if hasattr(main_v2, 'build_application'):
                print("✓ build_application function exists")
            else:
                print("✗ build_application function missing")
                return False
            
            if hasattr(main_v2, 'main'):
                print("✓ main function exists")
            else:
                print("✗ main function missing")
                return False
            
            if hasattr(main_v2, 'database'):
                print("✓ database object exists")
            else:
                print("✗ database object missing")
                return False
            
            return True
        except Exception as e:
            print(f"✗ Error loading main_v2: {e}")
            import traceback
            traceback.print_exc()
            return False
            
    except Exception as e:
        print(f"✗ Import error: {e}")
        return False

def test_startup_simulation():
    """Simulate bot startup without actually running polling."""
    print("\n=== TEST 6: Startup Simulation ===")
    try:
        from database import QuestionDatabase
        from telegram.ext import Application, CommandHandler
        
        # Simulate token loading
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        if not token:
            print("⚠ TOKEN not set - using dummy token for simulation")
            token = "DUMMY:TOKEN"
        else:
            print(f"✓ Token loaded: {token[:10]}...")
        
        # Simulate database initialization
        db = QuestionDatabase()
        db.initialize()
        print("✓ Database initialized")
        
        # Simulate handler setup
        async def dummy_start(update, context):
            pass
        
        app = Application.builder().token(token).build()
        app.add_handler(CommandHandler("start", dummy_start))
        print("✓ Application built with handlers")
        
        print("\n✅ Startup simulation successful!")
        print("   Bot WOULD start polling here (not actually connecting to Telegram)")
        return True
        
    except Exception as e:
        print(f"\n✗ Startup simulation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("=" * 70)
    print("NEET UG Bot Diagnostic Suite")
    print("=" * 70)
    
    results = []
    results.append(("Environment Variables", test_environment()))
    results.append(("Database Module", test_database_import()))
    results.append(("Handler Imports", test_handlers_import()))
    results.append(("Application Building", test_application_building()))
    results.append(("main_v2 Import", test_main_v2_import()))
    results.append(("Startup Simulation", test_startup_simulation()))
    
    print("\n" + "=" * 70)
    print("DIAGNOSTIC SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status:10} - {test_name}")
    
    print(f"\nResult: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✅ All diagnostics passed!")
        print("\nIf bot is not responding in Telegram:")
        print("1. Verify TELEGRAM_BOT_TOKEN is set: export TELEGRAM_BOT_TOKEN='your-token'")
        print("2. Check Telegram bot is responding (message @BotFather)")
        print("3. Run: python main_v2.py (or python main.py after deployment)")
        print("4. Send /start command to bot in Telegram")
    else:
        print("\n❌ Some tests failed. Check output above.")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
