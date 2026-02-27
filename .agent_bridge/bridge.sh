#!/bin/bash
# ECOS Agent Communication Bridge
# Run this in WSL or Git Bash to maintain persistent connection

AGENT_DIR="/mnt/e/teddy-os-real/.agent_bridge"
mkdir -p "$AGENT_DIR"

echo "=== ECOS Agent Bridge ==="
echo "Monitoring: $AGENT_DIR"
echo ""

# Initialize session
echo "$(date -Iseconds) | Agent online" > "$AGENT_DIR/status.log"

# Watch for commands
while true; do
    if [ -f "$AGENT_DIR/command.txt" ]; then
        CMD=$(cat "$AGENT_DIR/command.txt")
        echo "[$(date +%H:%M:%S)] Received: $CMD"
        
        # Process command
        case "$CMD" in
            "build")
                cd /mnt/e/teddy-os-real
                echo "Building kernel..."
                make clean > "$AGENT_DIR/build.log" 2>&1
                make >> "$AGENT_DIR/build.log" 2>&1
                echo "$(date -Iseconds) | Build complete" > "$AGENT_DIR/response.txt"
                ;;
            "test")
                echo "$(date -Iseconds) | Test mode: Run test_qemu.bat in Windows" > "$AGENT_DIR/response.txt"
                ;;
            "status")
                echo "$(date -Iseconds) | Kernel: $(ls -lh /mnt/e/teddy-os-real/build/kernel.elf 2>/dev/null | awk '{print $5}' || echo 'NOT BUILT')" > "$AGENT_DIR/response.txt"
                ;;
            "exit")
                echo "$(date -Iseconds) | Bridge shutting down" > "$AGENT_DIR/status.log"
                rm -f "$AGENT_DIR/command.txt"
                exit 0
                ;;
            *)
                echo "$(date -Iseconds) | Unknown command: $CMD" > "$AGENT_DIR/response.txt"
                ;;
        esac
        
        rm -f "$AGENT_DIR/command.txt"
    fi
    
    sleep 2
done
