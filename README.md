# BSK-cFS UDP Bridge

Connects [Basilisk](https://github.com/AVSLab/basilisk) astrodynamic simulations 
to NASA [cFS](https://github.com/nasa/cFS) flight software via a bidirectional UDP bridge.

## Motivation

Basilisk (BSK) provides high-fidelity spacecraft dynamics, orbital mechanics, and 
sensor/actuator models for mission design and analysis. cFS is the real-time flight 
software framework used on NASA missions. This bridge enables **hardware-in-the-loop** 
and **software-in-the-loop** testing where:

- **BSK** acts as the high-fidelity physics plant (orbital dynamics, flexible bodies, sensors)
- **cFS** runs real flight software (attitude control, navigation, fault protection)
- The two communicate over UDP using standard CCSDS packet framing

This allows mission teams to validate flight software against realistic dynamics 
before deployment, using the same code that will fly on the spacecraft.

## Quickstart
### Launching Basilisk and Vizard in Headless Mode
1. `scenarioVizPoint_noDisplay.py` launches the Basilisk simulation with the option `noDisplay=True` which has a number of side effects.
2. The following command will launch Vizard with no display, but it will still capture render frames for the cameras in this mode:
    - `./Vizard.x86_64 --args -logFile - -batchmode -noDisplay tcp://localhost:5556`
