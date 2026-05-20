import React from 'react';
import {
  EditOutlined,
  GlobalOutlined,
  SearchOutlined,
  SunOutlined,
} from '@ant-design/icons';
import { ThoughtChain } from '@ant-design/x';
import { Flex, Typography } from 'antd';

const { Text } = Typography;

const onClick = () => {
  console.log('Item Click');
};

const ThoughtChainDemo: React.FC = () => {
  return (
    <Flex vertical gap="middle" style={{ padding: 20 }}>
      {/* loading */}
      <Flex gap="small" align="flex-start">
        <Text>loading:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item variant="solid" status="loading" title="Tool Calling" />
          <ThoughtChain.Item variant="outlined" status="loading" title="Tool Calling" />
          <ThoughtChain.Item variant="text" status="loading" title="Tool Calling" />
        </Flex>
      </Flex>

      {/* success */}
      <Flex gap="small">
        <Text>success:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item variant="solid" status="success" title="Finished" />
          <ThoughtChain.Item variant="outlined" status="success" title="Finished" />
          <ThoughtChain.Item variant="text" status="success" title="Finished" />
        </Flex>
      </Flex>

      {/* error */}
      <Flex gap="small">
        <Text>error:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item variant="solid" status="error" title="Error" />
          <ThoughtChain.Item variant="outlined" status="error" title="Error" />
          <ThoughtChain.Item variant="text" status="error" title="Error" />
        </Flex>
      </Flex>

      {/* abort */}
      <Flex gap="small">
        <Text>abort:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item variant="solid" status="abort" title="Aborted" />
          <ThoughtChain.Item variant="outlined" status="abort" title="Aborted" />
          <ThoughtChain.Item variant="text" status="abort" title="Aborted" />
        </Flex>
      </Flex>

      {/* icon */}
      <Flex gap="small">
        <Text>icon:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item icon={<SunOutlined />} title="Task Completed" />
        </Flex>
      </Flex>

      {/* click */}
      <Flex gap="small">
        <Text>click:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item
            onClick={onClick}
            icon={<GlobalOutlined />}
            title="Open Web"
            description="https://x.ant.design"
          />
          <ThoughtChain.Item
            onClick={onClick}
            icon={<EditOutlined />}
            title="Create File"
            description="todo.md"
          />
          <ThoughtChain.Item
            onClick={onClick}
            icon={<SearchOutlined />}
            title="Search"
            description="Route"
          />
        </Flex>
      </Flex>

      {/* blink */}
      <Flex gap="small">
        <Text>blink:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item blink icon={<SunOutlined />} title="Blink Item" />
        </Flex>
      </Flex>

      {/* disabled */}
      <Flex gap="small">
        <Text>disabled:</Text>
        <Flex wrap gap="middle">
          <ThoughtChain.Item disabled icon={<SunOutlined />} title="Disabled" />
          <ThoughtChain.Item disabled status="error" title="Error Disabled" />
        </Flex>
      </Flex>
    </Flex>
  );
};

export default ThoughtChainDemo;