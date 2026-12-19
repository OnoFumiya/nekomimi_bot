import os
import subprocess
from ament_index_python.packages import get_package_share_directory

from launch_ros.actions import Node, ComposableNodeContainer
from launch_ros.descriptions import ComposableNode

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, RegisterEventHandler, IncludeLaunchDescription, EmitEvent, Shutdown
from launch.events import Shutdown as ShutdownEvent
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
from launch.event_handlers import OnProcessExit
from launch.conditions import IfCondition

import xacro


def generate_launch_description():
    arg_robot_name = DeclareLaunchArgument('robot_name', default_value='nekomimi_bot')

    arg_robot_coords_x = DeclareLaunchArgument('robot_coords_x', default_value='0')
    arg_robot_coords_y = DeclareLaunchArgument('robot_coords_y', default_value='0')
    arg_robot_coords_z = DeclareLaunchArgument('robot_coords_z', default_value='0')
    arg_robot_coords_Y = DeclareLaunchArgument('robot_coords_Y', default_value='0')

    arg_hardware_mode  = DeclareLaunchArgument('hardware_mode' , default_value='real')

    arg_use_head_camera = DeclareLaunchArgument('use_head_camera', default_value='True')
    arg_use_lidar = DeclareLaunchArgument('use_lidar', default_value='True')

    arg_enable_rviz = DeclareLaunchArgument('enable_rviz', default_value='True')

    return LaunchDescription([
        arg_robot_name,
        arg_robot_coords_x,
        arg_robot_coords_y,
        arg_robot_coords_z,
        arg_robot_coords_Y,
        arg_hardware_mode,
        arg_use_head_camera,
        arg_use_lidar,
        arg_enable_rviz,
        OpaqueFunction(function = launch_gz),
    ])


def launch_gz(context, *args, **kwargs):
    robot_name = LaunchConfiguration('robot_name').perform(context)

    robot_coords_x = LaunchConfiguration('robot_coords_x').perform(context)
    robot_coords_y = LaunchConfiguration('robot_coords_y').perform(context)
    robot_coords_z = LaunchConfiguration('robot_coords_z').perform(context)
    robot_coords_Y = LaunchConfiguration('robot_coords_Y').perform(context)

    hardware_mode = LaunchConfiguration('hardware_mode').perform(context)

    use_head_camera = LaunchConfiguration('use_head_camera').perform(context)
    use_lidar = LaunchConfiguration('use_lidar').perform(context)

    ftc_sl_port = ''
    lds_sl_port = ''
    if hardware_mode == 'real':
        ftc_sl_port = str(os.environ.get('FTC_SL_PORT'))
        print('Feetech Serial Port : ' + ftc_sl_port)
        lds_sl_port = str(os.environ.get('LDS_SL_PORT'))
        print('HLDS Serial Port : ' + lds_sl_port)
        use_sim_time = False
    elif hardware_mode == 'mock':
        use_sim_time = False
    else: # gazebo or mujoco or webots
        use_sim_time = True

    robot_description_path = os.path.join(get_package_share_directory(
        'nekomimi_bot_description'), 
        'robots',
        'nekomimi_bot_robot.urdf.xacro'
    )

    wheel_controller_config = os.path.join(get_package_share_directory(
        'nekomimi_bot_bringup'), 
        'config',
        'wheel_controller.yaml'
    )

    xacro_args = [
        'xacro', robot_description_path,
        f'hardware_mode:={hardware_mode}',
        f'robot_name:={robot_name}',
        f'ftc_sl_port:={ftc_sl_port}',
        f'use_head_camera:={use_head_camera}',
        f'use_lidar:={use_lidar}',
    ]
    robot_description = subprocess.check_output(xacro_args).decode('utf-8')

    controller_config = os.path.join(get_package_share_directory(
        'nekomimi_bot_bringup'),
        'config',
        'controllers.yaml'
    )


    joint_state_broadcaster = Node(
        package='controller_manager',
        executable='spawner',
        # name='joint_state_broadcaster',
        namespace=robot_name,
        arguments=[
            'joint_state_broadcaster',
            '-c', 'controller_manager',
        ],
    )

    if hardware_mode == 'gazebo':
        gz_spawn_entity_node = Node(
            package='ros_gz_sim',
            executable='create',
            namespace=robot_name,
            arguments=[
                '-topic', '/' + robot_name + '/robot_description',
                '-name', robot_name,
                '-x', robot_coords_x,
                '-y', robot_coords_y,
                '-z', robot_coords_z,
                '-Y', robot_coords_Y,
            ],
            output='screen',
        )

        gz_bridge_node = Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            namespace=robot_name,
            arguments=[
                        "/" + robot_name + "/joint_states" + "@sensor_msgs/msg/JointState" + "[ignition.msgs.Model",
                        "/" + robot_name + "/head_camera/color/image_raw" + "@sensor_msgs/msg/Image" + "[ignition.msgs.Image",
                        "/" + robot_name + "/head_camera/depth/image_rect_raw" + "@sensor_msgs/msg/Image" + "[ignition.msgs.Image",
                        "/" + robot_name + "/head_camera/color/camera_info" + "@sensor_msgs/msg/CameraInfo" + "[ignition.msgs.CameraInfo",
                        "/" + robot_name + "/scan" + "@sensor_msgs/msg/LaserScan" + "[ignition.msgs.LaserScan",
                        # "/" + robot_name + "/imu" + "@sensor_msgs/msg/Imu" + "[ignition.msgs.IMU",
                    ],
            output='screen'
        )

        joint_state_broadcaster_late = RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=gz_spawn_entity_node,
                on_exit=[joint_state_broadcaster],
            )
        )

        origin_nodes = [gz_spawn_entity_node, gz_bridge_node, joint_state_broadcaster_late]

    elif hardware_mode == 'mujoco':
        mujoco_plugins_file = os.path.join(get_package_share_directory(
            'nekomimi_bot_bringup'),
            'config',
            'mujoco_ros2_control_plugins.yaml'
        )
        controller_manager = Node(
            package="mujoco_ros2_control",
            executable="ros2_control_node",
            namespace=robot_name,
            emulate_tty=True,
            output="both",
            parameters=[
                {
                    "use_sim_time": use_sim_time,
                    "mujoco_plugins.head_camera.head_camera.frame_name": robot_name + "/head_camera_depth_optical_frame",
                    "mujoco_plugins.lidar.lidar2d.frame_name": robot_name + "/lidar_link",
                    "mujoco_plugins.lidar.lidar2d.topic": "/" + robot_name + "/scan",
                },
                controller_config,
                mujoco_plugins_file,
            ],
            on_exit=Shutdown(),
        )
        origin_nodes = [controller_manager, joint_state_broadcaster]

    elif hardware_mode == 'webots':
        from webots_ros2_driver.webots_launcher import WebotsLauncher
        from webots_ros2_driver.webots_controller import WebotsController
        from webots_ros2_driver.wait_for_controller_connection import WaitForControllerConnection

        webots = WebotsLauncher(
            world=str(os.path.join(get_package_share_directory('nekomimi_bot_description'), 'worlds', 'example.wbt')),
            mode='realtime',
            ros2_supervisor=True
        )
        controller = WebotsController(
            namespace=robot_name,
            robot_name='nekomimi_bot_robot',
            parameters=[
                {
                    'robot_description': robot_description_path,
                    'xacro_mappings': xacro_args[2:],
                    'use_sim_time': use_sim_time,
                    'set_robot_state_publisher': False,
                },
                controller_config,
            ],
            respawn=True
        )
        # Wait for the simulation to be ready to start navigation nodes
        waiting_nodes = WaitForControllerConnection(
            target_driver=controller,
            nodes_to_start=[joint_state_broadcaster]
        )

        # This action will kill all nodes once the Webots simulation has exited
        kill_webots_on_exit = RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=webots,
                on_exit=[
                    EmitEvent(event=ShutdownEvent())
                ],
            )
        )
        origin_nodes = [webots, webots._supervisor, controller, waiting_nodes, kill_webots_on_exit]

    else:
        controller_manager = Node(
            package="controller_manager",
            executable="ros2_control_node",
            namespace=robot_name,
            parameters=[
                {"robot_description": robot_description}, controller_config],
            output="screen",
        )
        origin_nodes = [controller_manager, joint_state_broadcaster]


    if hardware_mode == 'real':
        lidar_node = IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([
                    FindPackageShare('hls_lfcd_lds_driver'),
                    'launch',
                    'hlds_laser.launch.py'
                ])
            ]),
            launch_arguments={
                'port': lds_sl_port,
                'namespace': robot_name,
                'frame_id' : 'lidar_link',
                'angle_min': '-1.57',
                'angle_max':  '1.57',
            }.items(),
            condition=IfCondition(LaunchConfiguration("use_lidar")),
        )

        # realsense_node = IncludeLaunchDescription(
        #     PythonLaunchDescriptionSource([
        #         PathJoinSubstitution([
        #             FindPackageShare('nekomimi_bot_bringup'),
        #             'launch',
        #             'rs.launch.py'
        #         ])
        #     ]),
        #     launch_arguments={
        #         'camera_namespace': robot_name,
        #         'tf_prefix' : robot_name + "/",
        #     }.items(),
        #     condition=IfCondition(LaunchConfiguration("use_head_camera")),
        # )
        # sensors_nodes = [lidar_node, realsense_node]
        sensors_nodes = [lidar_node]

    elif hardware_mode == 'mock':
        static_tf_node = Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='static_tf_pub',
            namespace=robot_name,
            arguments=[
                '--x', robot_coords_x,
                '--y', robot_coords_y,
                '--z', robot_coords_z,
                '--yaw', robot_coords_Y,
                '--frame-id', 'dummy_base',
                '--child-frame-id', robot_name + '/odom',
            ],
            parameters=[{'use_sim_time': use_sim_time}],
        )
        sensors_nodes = [static_tf_node]

    else:
        static_tf_node = Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='static_tf_pub',
            namespace=robot_name,
            arguments=[
                '--x', '0.0',
                '--y', '0.0',
                '--z', '0.0',
                '--qx', '-0.5',
                '--qy', '0.5',
                '--qz', '-0.5',
                '--qw', '0.5',
                '--frame-id', robot_name + '/head_camera_link',
                '--child-frame-id', robot_name + '/head_camera_depth_optical_frame',
            ],
            parameters=[{'use_sim_time': use_sim_time}],
        )

        container = ComposableNodeContainer(
            name='point_cloud_container',
            namespace=robot_name,
            package='rclcpp_components',
            executable='component_container',
            composable_node_descriptions=[
                ComposableNode(
                    package='depth_image_proc',
                    plugin='depth_image_proc::PointCloudXyzrgbNode',
                    name='point_cloud_xyzrgb_node',
                    namespace=robot_name,
                    remappings=[
                        ('rgb/camera_info', '/' + robot_name + '/head_camera/color/camera_info'),
                        ('rgb/image_rect_color', '/' + robot_name + '/head_camera/color/image_raw'),
                        ('depth_registered/image_rect', '/' + robot_name + '/head_camera/depth/image_rect_raw'),
                        ('points', '/' + robot_name + '/head_camera/depth/color/points'),
                    ],
                    parameters=[{'use_sim_time': use_sim_time}],
                ),
            ],
            output='screen',
            condition=IfCondition(LaunchConfiguration("use_head_camera")),
        )
        sensors_nodes = [static_tf_node, container]


    head_position_controller = Node(
        package='controller_manager',
        executable='spawner',
        # name='head_position_controller',
        namespace=robot_name,
        arguments=[
            'head_position_controller',
            '-c', 'controller_manager', '--activate'
        ],
        parameters=[controller_config],
    )

    mobile_base_position_controller = Node(
        package='controller_manager',
        executable='spawner',
        # name='mobile_base_position_controller',
        namespace=robot_name,
        arguments=[
            'mobile_base_position_controller',
            '-c', 'controller_manager', '--activate'
        ],
        parameters=[controller_config],
    )

    velocity_controller = Node(
        package='controller_manager',
        executable='spawner',
        # name='velocity_controller',
        namespace=robot_name,
        arguments=[
            'velocity_controller',
            '-c', 'controller_manager', '--activate'
        ],
        parameters=[controller_config],
    )

    robot_state_publisher_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        namespace=robot_name,
        parameters=[
            {"frame_prefix": robot_name + '/'},
            {"robot_description": robot_description},
            {"use_sim_time": use_sim_time},
        ],
        output="screen",
    )

    library_server_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            PathJoinSubstitution([
                FindPackageShare('nekomimi_bot_library'),
                'launch',
                'library_server.launch.py'
            ])
        ]),
        launch_arguments={
            'robot_name': robot_name,
            'use_sim_time': str(use_sim_time),
        }.items(),
    )

    move_base_node = Node(
        package="nekomimi_bot_bringup",
        executable="nekomimi_bot_wheel_node",
        name="wheel_controller",
        namespace=robot_name,
        parameters=[
            wheel_controller_config,
            {"use_sim_time": use_sim_time},
            {"pc_battery_topic": "/battery_state"},
            # {"pc_battery_topic": ""},
            {"dummy_battery_value": 100},
            # {"dummy_battery_value": -1},
        ],
        output="screen",
    )

    if hardware_mode == "real" or hardware_mode == "mock":
        rviz_config = os.path.join(get_package_share_directory("nekomimi_bot_bringup"), 'rviz', hardware_mode + '.rviz')
    else:
        rviz_config = os.path.join(get_package_share_directory("nekomimi_bot_bringup"), 'rviz', 'sim.rviz')
    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        namespace=robot_name,
        name='rviz2',
        parameters=[
            {"use_sim_time": use_sim_time},
        ],
        arguments=['-d', rviz_config],
        condition=IfCondition(LaunchConfiguration("enable_rviz")),
        output='screen',
    )


    return [
        *origin_nodes,
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster,
                on_exit=[head_position_controller],
            )
        ),
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster,
                on_exit=[mobile_base_position_controller],
            )
        ),
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster,
                on_exit=[velocity_controller],
            )
        ),
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=joint_state_broadcaster,
                on_exit=[move_base_node],
            )
        ),
        # RegisterEventHandler(
        #     event_handler=OnProcessExit(
        #         target_action=joint_state_broadcaster,
        #         on_exit=[library_server_launch],
        #     )
        # ),
        robot_state_publisher_node,
        *sensors_nodes,
        rviz_node,
    ]
