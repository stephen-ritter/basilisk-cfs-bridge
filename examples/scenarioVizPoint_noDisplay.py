#
# Basilisk Scenario - Minimal noDisplay Mode with Camera Image Capture
#
# Purpose:  Run a spacecraft simulation in headless mode and capture
#           camera images to disk via Vizard.
#
# Key components:
# - camera.Camera() module receives rendered images from Vizard via ZMQ
# - Images saved as PNG files when saveImages = 1
#

import glob
import os
import re

import cv2
import numpy as np
from Basilisk import __path__

bskPath = __path__[0]

# import message declarations
from Basilisk.architecture import messaging

# import FSW Algorithm related support
from Basilisk.fswAlgorithms import attTrackingError, inertial3D, mrpFeedback

# import simulation related support
from Basilisk.simulation import (
    camera,
    extForceTorque,
    simpleNav,
    spacecraft,
)
from Basilisk.utilities import (
    SimulationBaseClass,
    macros,
    orbitalMotion,
    simHelpers,
    simIncludeGravBody,
    vizSupport,
)


def run():
    """Run the spacecraft simulation in noDisplay mode with camera image capture."""

    # --- Simulation setup ---
    simTaskName = "simTask"
    cameraTaskName = "cameraTask"
    simProcessName = "simProcess"

    scSim = SimulationBaseClass.SimBaseClass()
    simulationTime = macros.min2nano(6.25)
    simulationTimeStep = macros.sec2nano(0.1)

    dynProcess = scSim.CreateNewProcess(simProcessName)
    dynProcess.addTask(scSim.CreateNewTask(simTaskName, simulationTimeStep))

    # --- Gravity model (Mars orbit) ---
    gravFactory = simIncludeGravBody.gravBodyFactory()
    mars = gravFactory.createMarsBarycenter()
    mars.isCentralBody = True
    mu = mars.mu

    cameraFOV = 50.0 * macros.D2R
    cameraResolution = [512, 512]

    # --- Spacecraft ---
    scObject = spacecraft.Spacecraft()
    scObject.ModelTag = "spacecraftBody"
    I_sc = [900.0, 0.0, 0.0, 0.0, 800.0, 0.0, 0.0, 0.0, 600.0]
    scObject.hub.mHub = 750.0
    scObject.hub.r_BcB_B = [[0.0], [0.0], [0.0]]
    scObject.hub.IHubPntBc_B = simHelpers.np2EigenMatrix3d(I_sc)
    gravFactory.addBodiesTo(scObject)
    scSim.AddModelToTask(simTaskName, scObject)

    # --- External torque actuator ---
    extFTObject = extForceTorque.ExtForceTorque()
    extFTObject.ModelTag = "externalDisturbance"
    scObject.addDynamicEffector(extFTObject)
    scSim.AddModelToTask(simTaskName, extFTObject)

    # --- Navigation ---
    sNavObject = simpleNav.SimpleNav()
    sNavObject.ModelTag = "SimpleNavigation"
    scSim.AddModelToTask(simTaskName, sNavObject)
    sNavObject.scStateInMsg.subscribeTo(scObject.scStateOutMsg)

    # --- Guidance (inertial pointing toward Mars) ---
    earthPoint = np.array([0.0, 0.0, 0.1])

    vehicleConfigOut = messaging.VehicleConfigMsgPayload(ISCPntB_B=I_sc)
    vcMsg = messaging.VehicleConfigMsg().write(vehicleConfigOut)

    inertial3DObj = inertial3D.inertial3D()
    inertial3DObj.ModelTag = "inertial3D"
    scSim.AddModelToTask(simTaskName, inertial3DObj)
    inertial3DObj.sigma_R0N = earthPoint.tolist()

    attError = attTrackingError.attTrackingError()
    attError.ModelTag = "attErrorInertial3D"
    scSim.AddModelToTask(simTaskName, attError)
    attError.attRefInMsg.subscribeTo(inertial3DObj.attRefOutMsg)
    attError.attNavInMsg.subscribeTo(sNavObject.attOutMsg)

    mrpControl = mrpFeedback.mrpFeedback()
    mrpControl.ModelTag = "mrpFeedback"
    scSim.AddModelToTask(simTaskName, mrpControl)
    mrpControl.guidInMsg.subscribeTo(attError.attGuidOutMsg)
    mrpControl.vehConfigInMsg.subscribeTo(vcMsg)
    extFTObject.cmdTorqueInMsg.subscribeTo(mrpControl.cmdTorqueOutMsg)
    mrpControl.K = 3.5
    mrpControl.Ki = -1  # integral feedback off
    mrpControl.P = 30.0

    # --- Initial states (Mars orbit) ---
    oe = orbitalMotion.ClassicElements()
    oe.a = 16000000
    oe.e = 0.1
    oe.i = 10.0 * macros.D2R
    oe.Omega = 25.0 * macros.D2R
    oe.omega = 10.0 * macros.D2R
    oe.f = 160.0 * macros.D2R
    rN, vN = orbitalMotion.elem2rv(mu, oe)

    scObject.hub.r_CN_NInit = rN
    scObject.hub.v_CN_NInit = vN
    scObject.hub.sigma_BNInit = [[0.1], [0.2], [-0.3]]
    scObject.hub.omega_BN_BInit = [[0.001], [-0.01], [0.03]]

    # --- Vizard noDisplay + Camera image capture ---
    viz = vizSupport.enableUnityVisualization(scSim, simTaskName, scObject, noDisplay=True)
    viz.settings.skyBox = "black"

    # Create camera module to receive images from Vizard and save to disk
    cameraMod = camera.Camera()
    cameraMod.ModelTag = "instrumentCamera"
    cameraMod.cameraIsOn = 1
    cameraMod.cameraID = 1

    # Camera parameters (must be set before registering with vizInterface)
    renderRateSec = 2.0
    cameraMod.renderRate = int(macros.sec2nano(renderRateSec))
    cameraMod.sigma_CB = [-0.333333, 0.333333, -0.333333]
    cameraMod.cameraPos_B = [5.0, 0.0, 0.0]
    cameraMod.resolution = cameraResolution
    cameraMod.fieldOfView = cameraFOV
    cameraMod.parentName = scObject.ModelTag
    cameraMod.skyBox = "black"

    # Register camera with Vizard FIRST (allocates opnavImageOutMsgs slot)
    viz.addCamMsgToModule(cameraMod.cameraConfigOutMsg)

    # NOW subscribe to the image output (slot exists after addCamMsgToModule)
    cameraMod.imageInMsg.subscribeTo(viz.opnavImageOutMsgs[0])

    # Enable image saving (folder next to this script)
    cameraMod.saveImages = 1
    scriptDir = os.path.dirname(os.path.abspath(__file__))
    imgFolder = os.path.join(scriptDir, "cameraImages/")
    if not os.path.exists(imgFolder):
        os.makedirs(imgFolder)
    cameraMod.saveDir = os.path.join(imgFolder, "cameraImage")
    print(f"Saving camera images to: {cameraMod.saveDir}*.png")

    # Add camera task (runs at render rate)
    dynProcess.addTask(scSim.CreateNewTask(cameraTaskName, macros.sec2nano(renderRateSec)))
    scSim.AddModelToTask(cameraTaskName, cameraMod)

    print("Running in noDisplay mode with camera image saving enabled")

    # --- Run simulation ---
    scSim.InitializeSimulation()
    scSim.ConfigureStopTime(simulationTime)
    scSim.ExecuteSimulation()

    print(f"Simulation complete. Images saved to {imgFolder}")

    # --- Stitch images into a video ---
    videoPath = os.path.join(imgFolder, "camera_video.mp4")
    images_to_video(imgFolder, videoPath, fps=0.5)  # 1 frame per 2 seconds


def natural_sort_key(s):
    """Sort strings with embedded numbers in natural order."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r"(\d+)", s)]


def images_to_video(img_folder, output_path, fps=30):
    """Stitch PNG images into an MP4 video using OpenCV."""
    # Collect all cameraImage*.png files, sorted naturally
    pattern = os.path.join(img_folder, "cameraImage*.png")
    image_files = sorted(glob.glob(pattern), key=natural_sort_key)

    if not image_files:
        print(f"No images found in {img_folder}")
        return

    print(f"Stitching {len(image_files)} images into {output_path}")

    # Load first image to get dimensions
    first_img = cv2.imread(image_files[0])
    if first_img is None:
        print(f"Failed to read first image: {image_files[0]}")
        return
    height, width = first_img.shape[:2]
    size = (width, height)

    # Create video writer (mp4v codec for broad compatibility)
    fourcc = cv2.VideoWriter.fourcc(*"mp4v")
    out = cv2.VideoWriter(output_path, fourcc, fps, size)

    for img_path in image_files:
        frame = cv2.imread(img_path)
        if frame is not None:
            out.write(frame)

    out.release()
    print(f"Video saved to {output_path}")


if __name__ == "__main__":
    run()
