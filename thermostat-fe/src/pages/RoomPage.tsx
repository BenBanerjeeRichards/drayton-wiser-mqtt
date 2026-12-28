import { TemperatureControl } from "../components/temperature-control/TemperatureControl";
import { useWiserRoom } from "../hooks/useWiserRoom";
import { useParams, useNavigate } from "react-router-dom";
import { Group } from "@mantine/core";
import { IconFlame } from "@tabler/icons-react";
import { PageHeader } from "../components/ui/PageHeader";
import { ScheduleLink } from "../components/ui/ScheduleLink";
import "../components/ui/page.css";

export function RoomPage() {
  const { roomId } = useParams<{ roomId: string }>();
  const navigate = useNavigate();
  const roomState = useWiserRoom(Number(roomId));

  if (!roomState) {
    return <>Loading...</>;
  }

  const {
    desiredSetpoint,
    setDesiredSetpoint,
    setpointTemperature,
    currentTemperature,
    roomName,
    nextSetpointUnix,
    controlSource,
    isFiring,
    cancelBoost,
    scheduleId,
  } = roomState;

  return (
    <div className="page">
      <PageHeader
        title={roomName}
        onBack={() => navigate("/")}
        subtitle={
          <Group gap={6}>
            Currently {currentTemperature.toFixed(1)}°
            {isFiring && (
              <Group gap={2} c="orange.7">
                <IconFlame size={16} />
                Heating
              </Group>
            )}
          </Group>
        }
      />

      <TemperatureControl
        setpointPending={desiredSetpoint?.temperature !== undefined}
        setpointDegrees={desiredSetpoint?.temperature || setpointTemperature}
        source={controlSource}
        onChange={(setpoint) => {
          setDesiredSetpoint(setpoint);
        }}
        nextSetpointUnix={nextSetpointUnix}
        onCancelBoost={cancelBoost}
      />

      {scheduleId !== null && <ScheduleLink scheduleId={scheduleId} />}
    </div>
  );
}
