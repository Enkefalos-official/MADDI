"""Start one MADDI run: Gazebo world, ROS-Gazebo bridge, N drone agents
and the coordinator.

  ros2 launch maddi swarm.launch.py drones:=3 fail:=1@60 gui:=true

fail:=<drone>@<seconds>  kills one drone that many seconds after start.
"""
import json
import subprocess

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, RegisterEventHandler, Shutdown
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def setup(context):
    n = int(LaunchConfiguration("drones").perform(context))
    seed = LaunchConfiguration("seed").perform(context)
    fail = LaunchConfiguration("fail").perform(context)
    gui = LaunchConfiguration("gui").perform(context) == "true"
    run = LaunchConfiguration("run_name").perform(context)
    out = LaunchConfiguration("out_dir").perform(context)
    scen = LaunchConfiguration("scenario").perform(context)
    nsurv = LaunchConfiguration("survivors").perform(context) or ("20" if scen == "campus" else "12")
    world, meta = f"/tmp/maddi_{run}.sdf", f"/tmp/maddi_{run}.json"
    subprocess.run(["ros2", "run", "maddi", "worldgen", "--drones", str(n), "--seed", seed,
                    "--scenario", scen, "--survivors", nsurv,
                    "--chase", LaunchConfiguration("chase").perform(context),
                    "--out", world, "--meta", meta], check=True)
    with open(meta) as f:
        flight = json.load(f)["flight"]

    fail_id, fail_t = -1, -1.0
    if fail:
        fail_id, fail_t = fail.split("@")
        fail_id, fail_t = int(fail_id), float(fail_t)

    gui_cfg = LaunchConfiguration("gui_config").perform(context)
    extra = ["--gui-config", gui_cfg] if (gui and gui_cfg) else []
    gz = ExecuteProcess(cmd=["gz", "sim", "-r", world] + extra + ([] if gui else ["-s"]), output="log")
    bridge_args = ["/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"]
    for i in range(n):
        d = f"drone_{i}"
        bridge_args += [f"/{d}/gazebo/command/twist@geometry_msgs/msg/Twist]gz.msgs.Twist",
                        f"/{d}/enable@std_msgs/msg/Bool]gz.msgs.Boolean",
                        f"/model/{d}/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry"]
    for c in [c for c in LaunchConfiguration("chase").perform(context).split(",") if c]:
        name = {"g": "ground", "h": "view_h", "w": "view_w", "t": "view_t", "q": "view_q"}.get(c, f"belly_{c[1:]}" if c.startswith("b") else f"drone_{c}")
        bridge_args.append(f"/chase/{name}@sensor_msgs/msg/Image[gz.msgs.Image")
    bridge = Node(package="ros_gz_bridge", executable="parameter_bridge",
                  arguments=bridge_args, output="log")
    sim = {"use_sim_time": True}
    agents = [Node(package="maddi", executable="drone_agent", name=f"agent_{i}", output="screen",
                   parameters=[sim, {"drone_id": i,
                                     "fail_at": fail_t if i == fail_id else -1.0,
                                     "altitude": flight["altitude"], "cruise": flight["cruise"]}])
              for i in range(n)]
    coord = Node(package="maddi", executable="coordinator", output="screen",
                 parameters=[sim, {"n_drones": n, "meta": meta, "out_dir": out, "run_name": run,
                                   "assist_named": LaunchConfiguration("assist").perform(context) == "true"}])
    stop = RegisterEventHandler(OnProcessExit(target_action=coord, on_exit=[Shutdown()]))
    return [gz, bridge, *agents, coord, stop]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("drones", default_value="3"),
        DeclareLaunchArgument("seed", default_value="7"),
        DeclareLaunchArgument("scenario", default_value="village"),
        DeclareLaunchArgument("survivors", default_value=""),
        DeclareLaunchArgument("chase", default_value=""),
        DeclareLaunchArgument("assist", default_value="false"),
        DeclareLaunchArgument("fail", default_value=""),
        DeclareLaunchArgument("gui", default_value="true"),
        DeclareLaunchArgument("run_name", default_value="run"),
        DeclareLaunchArgument("gui_config", default_value=""),
        DeclareLaunchArgument("out_dir", default_value="/tmp/maddi_out"),
        OpaqueFunction(function=setup),
    ])
