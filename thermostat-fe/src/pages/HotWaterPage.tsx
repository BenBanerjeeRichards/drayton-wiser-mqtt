import { useParams, useNavigate } from "react-router-dom";
import { Button, Group, SimpleGrid, Stack, Text, ThemeIcon } from "@mantine/core";
import { IconCalendar, IconDroplet, IconFlame, IconRocket } from "@tabler/icons-react";
import { BottomSheet } from "../components/ui/BottomSheet";
import { PageHeader } from "../components/ui/PageHeader";
import { ScheduleLink } from "../components/ui/ScheduleLink";
import "../components/ui/page.css";
import { useWiserHotWater } from "../hooks/useWiserHotWater";
import { useState } from "react";

export function HotWaterPage() {
  const { channelId } = useParams<{ channelId: string }>();
  const navigate = useNavigate();
  const [boostModalOpen, setBoostModalOpen] = useState(false);

  const hwState = useWiserHotWater(Number(channelId));

  if (!hwState) {
    return <>Loading...</>;
  }

  const formatTime = (unixTimestamp: number | null) => {
    if (!unixTimestamp) return null;
    const date = new Date(unixTimestamp * 1000);
    const hours = date.getHours().toString().padStart(2, "0");
    const minutes = date.getMinutes().toString().padStart(2, "0");
    return `${hours}:${minutes}`;
  };

  const handleBoostSelect = (hours: number) => {
    hwState.boost(hours * 60);
    setBoostModalOpen(false);
  };

  const isBoosting = hwState.controlSource === "Boost" && hwState.boostEndsAtUnix;

  return (
    <div className="page">
      <PageHeader title="Hot Water" onBack={() => navigate("/")} />

      <div className="hero" data-tone={hwState.isFiring ? "hot" : "off"}>
        <ThemeIcon size={88} variant="white" color={hwState.isFiring ? "orange" : "gray"}>
          {hwState.isFiring ? <IconFlame size={44} /> : <IconDroplet size={44} />}
        </ThemeIcon>
        <Text fz={40} fw={700} lh={1.1} c={hwState.isFiring ? "orange.9" : "gray.7"}>
          {hwState.isFiring ? "Heating" : "Off"}
        </Text>
        {isBoosting && (
          <Text size="sm" fw={500} c="dark.3">
            Boost until {formatTime(hwState.boostEndsAtUnix)}
          </Text>
        )}
        {hwState.controlSource === "Schedule" && (
          <Group gap={6} c="dark.3">
            <IconCalendar size={16} />
            <Text size="sm" fw={500}>
              Following schedule
            </Text>
          </Group>
        )}
      </div>

      {isBoosting && (
        <Button variant="light" color="red" size="lg" onClick={hwState.cancelBoost}>
          Cancel boost
        </Button>
      )}

      {hwState.controlSource === "Schedule" && (
        <Button size="lg" leftSection={<IconRocket size={20} />} onClick={() => setBoostModalOpen(true)}>
          Boost hot water
        </Button>
      )}

      {hwState.scheduleId !== null && <ScheduleLink scheduleId={hwState.scheduleId} />}

      <BottomSheet opened={boostModalOpen} onClose={() => setBoostModalOpen(false)}>
        <Stack maw={420} mx="auto">
          <Text fw={700} ta="center">
            Boost for how long?
          </Text>
          <SimpleGrid cols={2} spacing="sm">
            {[1, 2].map((hours) => (
              <Button key={hours} variant="default" size="lg" onClick={() => handleBoostSelect(hours)}>
                {hours === 1 ? "1 hour" : `${hours} hours`}
              </Button>
            ))}
          </SimpleGrid>
        </Stack>
      </BottomSheet>
    </div>
  );
}
