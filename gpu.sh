# Source from the launcher to prefer the discrete GPU on PRIME laptops.
if [[ "${SEA_GPU:-auto}" != "software" ]] && nvidia-smi -L 2>/dev/null | grep -q NVIDIA; then
    export __NV_PRIME_RENDER_OFFLOAD=1
    export __GLX_VENDOR_LIBRARY_NAME=nvidia
    export __VK_LAYER_NV_optimus=NVIDIA_only
fi
