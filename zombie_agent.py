

    def move_little_to(self, tx, ty):
        # 목표 방향으로 프레임 시간만큼 이동
        self.dir = math.atan2(ty - self.y, tx - self.x)
        distance = RUN_SPEED_PPS * game_framework.frame_time
        self.x += distance * math.cos(self.dir)
        self.y += distance * math.sin(self.dir)

    def move_to(self, r=0.5):
        self.state = 'Walk'
        self.move_little_to(self.tx, self.ty)

        # 중복된 y 이동 제거 (move_little_to에서 이미 이동 처리함)
        if self.distance_less_than(self.tx, self.ty, self.x, self.y, r):
            self.state = 'Idle'
            return BehaviorTree.SUCCESS
        else:
            return BehaviorTree.RUNNING

    def set_random_location(self):
        self.tx, self.ty = random.randint(100, 1280 - 100), random.randint(100, 1024 - 100)
        return BehaviorTree.SUCCESS

    def if_boy_nearby(self, r):
        # 소년 객체가 존재하고, 거리가 'r' 미터 이내인지 확인
        if common.boy:
            if self.distance_less_than(common.boy.x, common.boy.y, self.x, self.y, r):
                return BehaviorTree.SUCCESS
        return BehaviorTree.FAIL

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

    def get_patrol_location(self):
        # 순찰 위치 목록에서 다음 목표 위치를 설정
        if not self.patrol_locations:
            return BehaviorTree.FAIL

        self.tx, self.ty = self.patrol_locations[self.loc_no]
        self.loc_no = (self.loc_no + 1) % len(self.patrol_locations)
        return BehaviorTree.SUCCESS

    def build_behavior_tree(self):
        # 1. Action 정의
        a1 = Action('지정된 목표 설정', self.set_target_location, 1000, 1000)
        a2 = Action('목표지점으로 이동', self.move_to, 0.5)
        a3 = Action('무작위 위치 설정', self.set_random_location)
        a4 = Action('소년에게 접근', self.move_to_boy)
        a5 = Action('순찰 위치 설정', self.get_patrol_location)

        # 2. Condition 정의
        c1 = Condition('소년이 근처에 있는가?', self.if_boy_nearby, 7)  # 7미터 이내 확인

        # 3. Sequence 및 Selector 구성
        move_to_target_location = Sequence('지정된 지점으로 이동', a1, a2)
        # if near는 a2와 동일한 역할을 하므로, a2로 대체합니다.

        wander = Sequence('Wander', a3, a2)  # 무작위 위치 설정 후 이동

        chase_boy = Sequence('소년을 추적', c1, a4)  # 소년이 근처에 있으면 -> 소년에게 접근

        patrol = Sequence('Patrol', a5, a2)  # 순찰 위치 설정 후 이동

        # 최상위 Selector: 추적 -> 순찰 -> 배회 순으로 시도
        root = Selector('좀비 행동', chase_boy, patrol, wander)

        self.bt = BehaviorTree(root)
