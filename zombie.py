from pico2d import *

import random
import math
import game_framework
import game_world
from behavior_tree import BehaviorTree, Action, Sequence, Condition, Selector
import common

# zombie Run Speed
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)

# zombie Action Speed
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10.0

animation_names = ['Walk', 'Idle']


class Zombie:
    images = None

    def load_images(self):
        if Zombie.images == None:
            Zombie.images = {}
            for name in animation_names:
                Zombie.images[name] = [load_image("./zombie/" + name + " (%d)" % i + ".png") for i in range(1, 11)]
            Zombie.font = load_font('ENCR10B.TTF', 40)
            Zombie.marker_image = load_image('hand_arrow.png')

    def __init__(self, x=None, y=None):
        self.x = x if x else random.randint(100, 1180)
        self.y = y if y else random.randint(100, 924)
        self.load_images()
        self.dir = 0.0
        self.speed = 0.0
        self.frame = random.randint(0, 9)
        self.state = 'Idle'
        self.ball_count = 0

        self.tx, self.ty = 1000, 1000

        # 순찰 위치 목록 (예시 값)
        self.patrol_locations = [
            (43, 274), (1118, 274), (1050, 494), (575, 804), (235, 991), (575, 804), (1050, 494), (1118, 274)
        ]
        self.loc_no = 0

        # 비헤이비어 트리 구성
        self.build_behavior_tree()
        # 시작 시 순찰 목표 하나 설정
        self.get_patrol_location()

    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

    def update(self):
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * game_framework.frame_time) % FRAMES_PER_ACTION
        if hasattr(self, 'bt') and self.bt:
            self.bt.run()

    def draw(self):
        if math.cos(self.dir) < 0:
            Zombie.images[self.state][int(self.frame)].composite_draw(0, 'h', self.x, self.y, 100, 100)
        else:
            Zombie.images[self.state][int(self.frame)].draw(self.x, self.y, 100, 100)
        # font/marker는 로드 시에만 존재
        if hasattr(Zombie, 'font'):
            Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        if hasattr(Zombie, 'marker_image'):
            Zombie.marker_image.draw(self.tx + 25, self.ty - 25)

        draw_rectangle(*self.get_bb())

    def handle_event(self, event):
        pass

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1

    # --- movement / util ---
    def set_target_location(self, x=None, y=None):
        if x is None or y is None:
            return BehaviorTree.FAIL
        self.tx, self.ty = x, y
        return BehaviorTree.SUCCESS

    def distance_less_than(self, x1, y1, x2, y2, r):
        r_in_pixels = PIXEL_PER_METER * r
        distance2 = (x1 - x2) ** 2 + (y1 - y2) ** 2
        return distance2 < (r_in_pixels ** 2)

    def move_little_to(self, tx, ty):
        # 목표 방향으로 프레임 시간만큼 이동
        self.dir = math.atan2(ty - self.y, tx - self.x)
        distance = RUN_SPEED_PPS * game_framework.frame_time
        self.x += distance * math.cos(self.dir)
        self.y += distance * math.sin(self.dir)

    # move_to: 목표(tx,ty)로 이동, 목표에 도달하면 SUCCESS
    def move_to(self, r=0.5):
        self.state = 'Walk'
        self.move_little_to(self.tx, self.ty)

        if self.distance_less_than(self.tx, self.ty, self.x, self.y, r):
            self.state = 'Idle'
            return BehaviorTree.SUCCESS
        else:
            return BehaviorTree.RUNNING

    def set_random_location(self):
        self.tx, self.ty = random.randint(100, 1280 - 100), random.randint(100, 1024 - 100)
        return BehaviorTree.SUCCESS

    # if_boy_nearby: 소년이 r 미터 이내에 있으면 SUCCESS
    def if_boy_nearby(self, r):
        if common.boy:
            if self.distance_less_than(common.boy.x, common.boy.y, self.x, self.y, r):
                return BehaviorTree.SUCCESS
        return BehaviorTree.FAIL

    # chase: 소년 방향으로 접근 (성공 조건: 거리 < r)
    def move_to_boy(self, r=0.5):
        if not common.boy:
            return BehaviorTree.FAIL

        self.state = 'Walk'
        self.move_little_to(common.boy.x, common.boy.y)

        if self.distance_less_than(common.boy.x, common.boy.y, self.x, self.y, r):
            self.state = 'Idle'
            return BehaviorTree.SUCCESS
        else:
            return BehaviorTree.RUNNING

    # flee: 소년으로부터 도망감 (성공 조건: 거리가 r 이상)
    def flee_from_boy(self, r=0.5):
        if not common.boy:
            return BehaviorTree.FAIL

        # 만약 아직 r 이내라면 도망치기
        if self.distance_less_than(common.boy.x, common.boy.y, self.x, self.y, r):
            self.state = 'Walk'
            # 소년으로부터 반대 방향으로 한 걸음 이동
            dx = self.x - common.boy.x
            dy = self.y - common.boy.y
            angle = math.atan2(dy, dx)
            # 목표를 현재 위치에서 반대 방향으로 조금 더 멀리 설정
            tx = self.x + math.cos(angle) * 200
            ty = self.y + math.sin(angle) * 200
            self.move_little_to(tx, ty)
            return BehaviorTree.RUNNING
        else:
            self.state = 'Idle'
            return BehaviorTree.SUCCESS

    # patrol: patrol_locations 순서대로 목표를 설정
    def get_patrol_location(self):
        if not self.patrol_locations:
            return BehaviorTree.FAIL
        self.tx, self.ty = self.patrol_locations[self.loc_no]
        self.loc_no = (self.loc_no + 1) % len(self.patrol_locations)
        return BehaviorTree.SUCCESS

    # 비교 조건: 좀비 공 개수가 소년 공 개수 이상인지?
    def is_zombie_has_more_or_equal_balls(self):
        if not common.boy:
            return BehaviorTree.FAIL
        return BehaviorTree.SUCCESS if self.ball_count >= common.boy.ball_count else BehaviorTree.FAIL

    def is_zombie_has_less_balls(self):
        if not common.boy:
            return BehaviorTree.FAIL
        return BehaviorTree.SUCCESS if self.ball_count < common.boy.ball_count else BehaviorTree.FAIL

    def build_behavior_tree(self):
        # Actions
        a_move_to = Action('목표지점으로 이동', self.move_to, 0.5)
        a_set_random = Action('무작위 위치 설정', self.set_random_location)
        a_get_patrol = Action('순찰 위치 설정', self.get_patrol_location)
        a_move_to_boy = Action('소년에게 접근', self.move_to_boy, 0.5)
        a_flee = Action('소년으로부터 도망', self.flee_from_boy, 7)  # 7m 범위에서 벗어나면 SUCCESS

        # Conditions
        c_boy_near = Condition('소년이 근처에 있는가?', self.if_boy_nearby, 7)

        # When boy is nearby: always chase (단순화)
        near_seq = Sequence('소년 근처 처리', c_boy_near, a_move_to_boy)

        wander = Sequence('Wander', a_set_random, a_move_to)
        patrol = Sequence('Patrol', a_get_patrol, a_move_to)

        # Top level: if near -> chase, else patrol then wander
        root = Selector('좀비 행동', near_seq, patrol, wander)

        self.bt = BehaviorTree(root)
