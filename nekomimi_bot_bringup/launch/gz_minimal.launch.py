import os

from ament_index_python.packages import get_package_share_directory

from launch_ros.actions import Node

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution


def generate_launch_description():
    robot_name = 'nekomimi_bot'

    # RoboCup JO2925 world
    world_file = os.path.join(get_package_share_directory('gazebo_worlds'), 'worlds', 'rcjo2025_arena.world.xacro')
    robot_coords = {"x": "-5.5", "y": "1.5", "z": "0.0", "yaw": "0.0"}

    # empty world
    # world_file = os.path.join(get_package_share_directory('nekomimi_bot_description'), 'worlds', 'empty.sdf')
    # robot_coords = {"x": "0.0", "y": "0.0", "z": "0.0", "yaw": "0.0"}

    new_resource_path = str(os.path.join(get_package_share_directory('nekomimi_bot_description'), ".."))
    current_gz_resource_path = str(os.environ.get('GZ_SIM_RESOURCE_PATH', ''))
    if (current_gz_resource_path != ""):
        updated_gz_resource_path = current_gz_resource_path + ":" + new_resource_path
    else:
        updated_gz_resource_path = new_resource_path
    env_gz_path_arg = SetEnvironmentVariable(
        name='GZ_SIM_RESOURCE_PATH',
        value=updated_gz_resource_path
    )

    return LaunchDescription([
        env_gz_path_arg,

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([
                    os.path.join(get_package_share_directory('ros_gz_sim'),
                    'launch',
                    'gz_sim.launch.py')
                ])
            ]),
            launch_arguments={
                'gz_args' : ' -r -v 4 ' + world_file,
            }.items()
        ),

        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                        "/clock" + "@rosgraph_msgs/msg/Clock" + "[ignition.msgs.Clock",
                        "/tf" + "@tf2_msgs/msg/TFMessage" + "[ignition.msgs.Pose_V",
                    ],
        ),

        # Launch Robot No. 1
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([
                    os.path.join(get_package_share_directory('nekomimi_bot_bringup'),
                    'launch',
                    'robot.launch.py')
                ])
            ]),
            launch_arguments={
                'robot_name': robot_name,
                'hardware_mode': 'gazebo',
                'use_lidar': 'True',
                'enable_rviz': 'True',

                'robot_coords_x': robot_coords['x'],
                'robot_coords_y': robot_coords['y'],
                'robot_coords_z': robot_coords['z'],
                'robot_coords_Y': robot_coords['yaw'],
            }.items()
        ),
    ])
