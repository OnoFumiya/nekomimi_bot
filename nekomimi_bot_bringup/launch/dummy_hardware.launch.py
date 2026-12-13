import os

from ament_index_python.packages import get_package_share_directory

from launch_ros.actions import Node

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution


def generate_launch_description():
    robot_name = 'nekomimi_bot'

    # RoboCup JO2925 world
    world_file = os.path.join(get_package_share_directory('gazebo_worlds'), 'worlds', 'rcjo2025_arena.world.xacro')
    robot_coords = {"x": "-5.5", "y": "1.5", "z": "0.0", "yaw": "0.0"}

    # empty world
    world_file = os.path.join(get_package_share_directory('nekomimi_bot_description'), 'worlds', 'empty.sdf')
    robot_coords = {"x": "0.0", "y": "0.0", "z": "0.0", "yaw": "0.0"}

    return LaunchDescription([
        Node(
            package='gazebo_worlds',
            executable='sdf_to_pcd.py',
            name='sdf_to_pcd',
            parameters=[
                {
                    "topic_name": "/" + robot_name + "/head_camera/depth/color/points",
                    "world_file": world_file,
                    "use_floor_pointcloud": True,
                    "base_tf_frame": "/" + robot_name + "/odom",
                    "robot_coords_x": float(robot_coords["x"]),
                    "robot_coords_y": float(robot_coords["y"]),
                    "robot_coords_z": float(robot_coords["z"]),
                    "robot_coords_yaw": float(robot_coords["yaw"]),
                },
            ],
            output="screen",
        ),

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
                'hardware_mode': 'mock',
                'enable_rviz': 'True',
            }.items()
        ),
    ])
