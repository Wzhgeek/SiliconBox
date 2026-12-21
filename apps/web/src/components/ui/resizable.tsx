import { GripVertical } from "lucide-react"
import {
  Group as PanelGroupPrimitive,
  Panel,
  Separator as PanelResizeHandlePrimitive,
} from "react-resizable-panels"
import type React from "react"

import { cn } from "@/lib/utils"

type ResizablePanelGroupProps = React.ComponentProps<typeof PanelGroupPrimitive> & {
  direction?: "horizontal" | "vertical"
}

const ResizablePanelGroup = ({
  className,
  direction,
  orientation,
  ...props
}: ResizablePanelGroupProps) => {
  const resolvedOrientation = orientation ?? direction ?? "horizontal"
  return (
    <PanelGroupPrimitive
      className={cn(
        "group/resizable flex h-full w-full data-[direction=vertical]:flex-col",
        className
      )}
      orientation={resolvedOrientation}
      data-direction={resolvedOrientation}
      {...props}
    />
  )
}

const ResizablePanel = Panel

const ResizableHandle = ({
  withHandle,
  className,
  ...props
}: React.ComponentProps<typeof PanelResizeHandlePrimitive> & {
  withHandle?: boolean
}) => (
  <PanelResizeHandlePrimitive
    className={cn(
      "relative flex w-px items-center justify-center bg-border after:absolute after:inset-y-0 after:left-1/2 after:w-1 after:-translate-x-1/2 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring focus-visible:ring-offset-1 group-data-[direction=vertical]/resizable:h-px group-data-[direction=vertical]/resizable:w-full group-data-[direction=vertical]/resizable:after:left-0 group-data-[direction=vertical]/resizable:after:h-1 group-data-[direction=vertical]/resizable:after:w-full group-data-[direction=vertical]/resizable:after:-translate-y-1/2 group-data-[direction=vertical]/resizable:after:translate-x-0 group-data-[direction=vertical]/resizable:[&>div]:rotate-90",
      className
    )}
    {...props}
  >
    {withHandle && (
      <div className="z-10 flex h-4 w-3 items-center justify-center rounded-sm border bg-border">
        <GripVertical className="h-2.5 w-2.5" />
      </div>
    )}
  </PanelResizeHandlePrimitive>
)

export { ResizablePanelGroup, ResizablePanel, ResizableHandle }
