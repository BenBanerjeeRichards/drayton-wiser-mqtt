import { ActionIcon, Button, Group, SimpleGrid, Stack, Text } from "@mantine/core";
import {
  IconCalendar,
  IconMinus,
  IconPlus,
  IconRocket,
  IconX,
} from "@tabler/icons-react";
import { useState } from "react";
import { BottomSheet } from "../ui/BottomSheet";
import "../ui/page.css";

export interface Setpoint {
  temperature: number;
  untilUnix: number;
}

export interface TemperatureControlProps {
  setpointDegrees: number;
  onChange: (setpoint: Setpoint) => void;
  nextSetpointUnix: number | null;
  setpointPending: boolean;
  source: string;
  onCancelBoost?: () => void;
  minTemp?: number;
  maxTemp?: number;
  step?: number;
}

export function TemperatureControl({
  setpointDegrees,
  onChange,
  nextSetpointUnix,
  setpointPending,
  source,
  onCancelBoost,
  minTemp = 10,
  maxTemp = 23,
  step = 0.5,
}: TemperatureControlProps) {
  const roundUpToNearest5Minutes = (unixTimestamp: number) => {
    const date = new Date(unixTimestamp * 1000);
    const minutes = date.getMinutes();
    const roundedMinutes = Math.ceil(minutes / 5) * 5;
    date.setMinutes(roundedMinutes, 0, 0);
    return Math.floor(date.getTime() / 1000);
  };

  const getMidnightTonight = () => {
    const midnight = new Date();
    midnight.setHours(24, 0, 0, 0);
    return Math.floor(midnight.getTime() / 1000);
  };

  const getDefaultDuration = () => {
    return nextSetpointUnix || getMidnightTonight();
  };

  const handleIncrement = () => {
    const newTemp = Math.min(setpointDegrees + step, maxTemp);
    if (newTemp !== setpointDegrees) {
      onChange({
        temperature: newTemp,
        untilUnix: getDefaultDuration(),
      });
    }
  };

  const handleDecrement = () => {
    const newTemp = Math.max(setpointDegrees - step, minTemp);
    if (newTemp !== setpointDegrees) {
      onChange({
        temperature: newTemp,
        untilUnix: getDefaultDuration(),
      });
    }
  };

  const handlePresetTemp = (temp: number) => {
    if (temp !== setpointDegrees) {
      onChange({
        temperature: temp,
        untilUnix: getDefaultDuration(),
      });
    }
  };

  const [durationModalOpen, setDurationModalOpen] = useState(false);
  const tone = setpointDegrees < 17 ? "cool" : setpointDegrees < 20 ? "warm" : "hot";

  const presetTemps = [15, 19, 20];

  const formatNextSetpointTime = () => {
    if (nextSetpointUnix === null) return null;

    const date = new Date(nextSetpointUnix * 1000);
    const hours = date.getHours().toString().padStart(2, "0");
    const minutes = date.getMinutes().toString().padStart(2, "0");
    const prefix = source === "Boost" ? "Boost until" : "Until";
    return `${prefix} ${hours}:${minutes}`;
  };

  const formatTime = (unixTimestamp: number) => {
    const date = new Date(unixTimestamp * 1000);
    const hours = date.getHours().toString().padStart(2, "0");
    const minutes = date.getMinutes().toString().padStart(2, "0");
    return `${hours}:${minutes}`;
  };

  const getTimeFromNowPlusHours = (hours: number) => {
    const futureTime = new Date();
    futureTime.setHours(futureTime.getHours() + hours);
    const unixTime = Math.floor(futureTime.getTime() / 1000);
    return roundUpToNearest5Minutes(unixTime);
  };

  const handleDurationSelect = (
    type: number | "midnight" | "next-schedule",
  ) => {
    let untilUnix: number;

    if (type === "midnight") {
      untilUnix = getMidnightTonight();
    } else if (type === "next-schedule") {
      untilUnix = nextSetpointUnix || getMidnightTonight();
    } else {
      // For hour-based durations, the rounding is already done in getTimeFromNowPlusHours
      untilUnix = getTimeFromNowPlusHours(type);
    }

    onChange({
      temperature: setpointDegrees,
      untilUnix,
    });

    setDurationModalOpen(false);
  };

  const durations = [
    ...[1, 2, 4, 6].map((hours) => ({
      label: hours === 1 ? "1 hour" : `${hours} hours`,
      until: getTimeFromNowPlusHours(hours),
      value: hours as number | "midnight" | "next-schedule",
    })),
    ...(nextSetpointUnix
      ? [{ label: "Next schedule", until: nextSetpointUnix, value: "next-schedule" as const }]
      : []),
    { label: "Midnight", until: getMidnightTonight(), value: "midnight" as const },
  ];
  const status = formatNextSetpointTime();

  return (
    <Stack gap="lg">
      <div className="hero" data-tone={tone}>
        <Group gap="lg" justify="center" wrap="nowrap">
          <ActionIcon
            size={60}
            variant="white"
            color="dark"
            onClick={handleDecrement}
            disabled={setpointDegrees <= minTemp}
            aria-label="Decrease temperature"
          >
            <IconMinus size={26} />
          </ActionIcon>

          <Text fz={64} fw={700} lh={1.1} w={150} ta="center" c={setpointPending ? "gray.5" : "dark.8"}>
            {setpointDegrees.toFixed(1)}°
          </Text>

          <ActionIcon
            size={60}
            variant="white"
            color="dark"
            onClick={handleIncrement}
            disabled={setpointDegrees >= maxTemp}
            aria-label="Increase temperature"
          >
            <IconPlus size={26} />
          </ActionIcon>
        </Group>

        {status &&
          (source === "Boost" ? (
            <Group gap="xs" justify="center">
              <Button
                variant="white"
                color="dark"
                onClick={() => setDurationModalOpen(true)}
                leftSection={<IconRocket size={16} />}
              >
                {status}
              </Button>
              <Button
                variant="white"
                color="red"
                onClick={onCancelBoost}
                disabled={setpointPending}
                leftSection={<IconX size={16} />}
              >
                Cancel
              </Button>
            </Group>
          ) : (
            <Group gap={6} justify="center" c="dark.3">
              {source === "Schedule" && <IconCalendar size={16} />}
              <Text size="sm" fw={500}>
                {status}
              </Text>
            </Group>
          ))}
      </div>

      <Group gap="sm" grow>
        {presetTemps.map((temp) => (
          <Button
            key={temp}
            size="md"
            variant={temp === setpointDegrees ? "filled" : "default"}
            onClick={() => handlePresetTemp(temp)}
          >
            {temp}°
          </Button>
        ))}
      </Group>

      <BottomSheet opened={durationModalOpen} onClose={() => setDurationModalOpen(false)}>
        <Stack maw={420} mx="auto">
          <Text fw={700} ta="center">
            Boost for how long?
          </Text>
          <SimpleGrid cols={2} spacing="sm">
            {durations.map((duration) => (
              <Button
                key={duration.label}
                variant="default"
                h="auto"
                py="sm"
                onClick={() => handleDurationSelect(duration.value)}
              >
                <Stack gap={2} align="center">
                  <div>{duration.label}</div>
                  <Text size="xs" c="dimmed">
                    Until {formatTime(duration.until)}
                  </Text>
                </Stack>
              </Button>
            ))}
          </SimpleGrid>
        </Stack>
      </BottomSheet>
    </Stack>
  );
}
